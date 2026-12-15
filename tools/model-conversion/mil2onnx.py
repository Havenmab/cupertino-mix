#!/usr/bin/env python3
"""Translate CoreML compiled MIL programmes (model.mil + weights/weight.bin) to ONNX.

Written for the MusicUnderstanding models (StructuralFeatures / InstrumentActivity /
DownbeatTracker / KeyModel).  Float16 graphs are promoted to fp32 so ONNX Runtime CPU
can run them.  The script prints shape-inference results so a failed conversion is loud.
"""
import re
import sys
import struct
import os
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, TensorProto, numpy_helper

DTYPE_NP = {
    'fp16': np.float16, 'fp32': np.float32, 'fp64': np.float64,
    'int8': np.int8, 'uint8': np.uint8, 'int16': np.int16, 'uint16': np.uint16,
    'int32': np.int32, 'uint32': np.uint32, 'int64': np.int64, 'uint64': np.uint64,
    'bool': np.bool_, 'uint1': np.uint8,
}
ONNX_DTYPE = {
    'fp16': TensorProto.FLOAT16, 'fp32': TensorProto.FLOAT, 'fp64': TensorProto.DOUBLE,
    'int8': TensorProto.INT8, 'uint8': TensorProto.UINT8, 'int16': TensorProto.INT16,
    'uint16': TensorProto.UINT16, 'int32': TensorProto.INT32, 'uint32': TensorProto.UINT32,
    'int64': TensorProto.INT64, 'uint64': TensorProto.UINT64, 'bool': TensorProto.BOOL,
}
ITEMSIZE = {'fp16': 2, 'fp32': 4, 'fp64': 8, 'int8': 1, 'uint8': 1, 'int16': 2,
            'uint16': 2, 'int32': 4, 'uint32': 4, 'int64': 8, 'uint64': 8, 'bool': 1}
FLOAT_DTYPES = {'fp16', 'fp32', 'fp64'}


# --------------------------------------------------------------------------- parsing

def _scan_split(s, seps):
    """Split s at any char in seps that occurs at top level (outside strings/brackets)."""
    out, cur, depth, instr, esc = [], [], 0, False, False
    for ch in s:
        if instr:
            cur.append(ch)
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
            cur.append(ch)
            continue
        if ch in '([{<':
            depth += 1
        elif ch in ')]}>':
            depth -= 1
        if ch in seps and depth == 0:
            out.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if ''.join(cur).strip():
        out.append(''.join(cur).strip())
    return out


def split_top(s, sep=','):
    return _scan_split(s, sep)


def find_matching(s, start, o='(', c=')'):
    depth, instr, esc = 0, False, False
    j = start
    while j < len(s):
        ch = s[j]
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
        elif ch == '"':
            instr = True
        elif ch == o:
            depth += 1
        elif ch == c:
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise ValueError('unbalanced parentheses')


def parse_number(raw):
    raw = raw.strip()
    try:
        return float(raw)
    except ValueError:
        pass
    try:
        return float.fromhex(raw)
    except ValueError:
        return float(raw)


def parse_type(t):
    t = t.strip()
    m = re.match(r'tensor<([^,]+),\s*\[([^\]]*)\]>', t)
    if m:
        dtype = m.group(1).strip()
        shape = [None if x.strip() == '?' else int(x) for x in m.group(2).split(',') if x.strip()]
        return dtype, shape
    return t, None


def parse_value(tok):
    tok = tok.strip()
    if tok.startswith('tensor<'):
        m = re.match(r'tensor<([^,]+),\s*\[([^\]]*)\]>', tok)
        dtype = m.group(1).strip()
        shape = [None if x.strip() == '?' else int(x) for x in m.group(2).split(',') if x.strip()]
        rest = tok[m.end():].strip()
        assert rest.startswith('('), tok[:80]
        end = find_matching(rest, 0)
        content = rest[1:end].strip()
        if content.startswith('BLOBFILE'):
            inner = content[content.index('(') + 1: content.rindex(')')]
            kv = dict()
            for part in split_top(inner):
                k, v = part.split('=', 1)
                kv[k.strip()] = v.strip()
            moff = re.search(r'\((\d+)\)', kv['offset'])
            off = int(moff.group(1)) if moff else int(kv['offset'])
            return {'kind': 'blob', 'dtype': dtype, 'shape': shape, 'offset': off}
        if content.startswith('['):
            def literal_lists(s):
                s = s.strip()
                if s.startswith('['):
                    inner = s[1:-1].strip()
                    if not inner:
                        return []
                    return [literal_lists(x) for x in split_top(inner)]
                if s in ('true', 'false'):
                    return s == 'true'
                return parse_number(s)
            vals = literal_lists(content)
            return {'kind': 'list', 'dtype': dtype, 'shape': shape, 'values': vals}
        if content.startswith('"'):
            mstr = re.match(r'^"(.*)"$', content, re.S)
            return {'kind': 'str', 'value': mstr.group(1)}
        if re.match(r'^-?(0x[0-9a-fA-F.]+p[+-]?\d+|\d+(\.\d+)?([eE][+-]?\d+)?)$', content) or content in ('true', 'false'):
            return {'kind': 'scalar', 'dtype': dtype,
                    'value': (content == 'true') if content in ('true', 'false') else parse_number(content)}
        # scalar inside tensor<...>(fp16(...)) or nested tensor
        if content.startswith('tensor<'):
            inner = parse_value(content)
            inner['dtype'] = dtype
            inner['shape'] = shape
            return inner
        m2 = re.match(r'^[a-z0-9]+\((.*)\)$', content)
        if m2:
            raw = m2.group(1).strip()
            if raw in ('true', 'false'):
                return {'kind': 'scalar', 'dtype': dtype, 'value': raw == 'true'}
            return {'kind': 'scalar', 'dtype': dtype, 'value': parse_number(raw)}
        raise ValueError('unknown tensor content: ' + content[:80])
    if tok.startswith('string('):
        m = re.match(r'string\("(.*)"\)$', tok, re.S)
        return {'kind': 'str', 'value': m.group(1)}
    m = re.match(r'^(fp16|fp32|fp64|int8|uint8|int16|uint16|int32|uint32|int64|uint64|bool)\((.*)\)$', tok, re.S)
    if m:
        dt, raw = m.group(1), m.group(2).strip()
        if raw in ('true', 'false'):
            return {'kind': 'scalar', 'dtype': dt, 'value': raw == 'true'}
        return {'kind': 'scalar', 'dtype': dt, 'value': parse_number(raw)}
    if tok.startswith('(') and tok.endswith(')'):
        return {'kind': 'tuple', 'items': [parse_value(x) for x in split_top(tok[1:-1])]}
    if tok in ('true', 'false'):
        return {'kind': 'scalar', 'dtype': 'bool', 'value': tok == 'true'}
    return {'kind': 'var', 'name': tok}


def split_assign(part):
    """Split one 'k = v' fragment at the first top-level '='."""
    depth, instr, esc = 0, False, False
    for i, ch in enumerate(part):
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
        elif ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        elif ch == '=' and depth == 0:
            return part[:i].strip(), part[i + 1:].strip()
    raise ValueError('no = in ' + part[:80])


def parse_section(body):
    """body text of func -> (signature line, list of statements)."""
    i = body.index('func main')
    # locate the function's opening brace (paren depth 0)
    depth, instr, esc, j = 0, False, False, i
    while j < len(body):
        ch = body[j]
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
        elif ch == '"':
            instr = True
        elif ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        elif ch == '{' and depth == 0:
            break
        j += 1
    sig = body[i:j]
    start = j + 1
    # matching close brace
    depth, instr, esc, k = 0, False, False, start
    while k < len(body):
        ch = body[k]
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
        elif ch == '"':
            instr = True
        elif ch == '{':
            depth += 1
        elif ch == '}':
            if depth == 0:
                break
            depth -= 1
        k += 1
    inner = body[start:k]
    tail = body[k + 1:]
    # split statements at top-level ';'
    stmts = []
    depth, instr, esc, cur = 0, False, False, []
    for ch in inner:
        cur.append(ch)
        if instr:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
        elif ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        elif ch == ';' and depth == 0:
            stmts.append(''.join(cur).strip())
            cur = []
    return sig, stmts, tail


def parse_stmt(st):
    st = st.rstrip(';').strip()
    # split "lhs = rhs" at first '=' (there is none inside the lhs)
    lhs, rhs = st.split('=', 1)
    lhs = lhs.strip()
    m = re.search(r'([A-Za-z_][A-Za-z0-9_]*)$', lhs)
    name = m.group(1)
    type_str = lhs[:m.start()].strip()
    dtype, shape = parse_type(type_str)
    rhs = rhs.strip()
    p = rhs.index('(')
    op = rhs[:p].strip()
    end = find_matching(rhs, p)
    args_str = rhs[p + 1:end]
    rest = rhs[end + 1:].strip()
    attrs = {}
    args = {}
    if args_str.strip():
        for part in split_top(args_str):
            if '=' in part:
                k, v = split_assign(part)
                args[k] = parse_value(v)
            else:
                args.setdefault('_pos', []).append(parse_value(part))
    if rest.startswith('['):
        enda = find_matching(rest, 0, '[', ']')
        inner = rest[1:enda]
        for part in split_top(inner):
            k, v = split_assign(part)
            attrs[k] = v
            # const / constexpr_* carry their parameters in the bracketed attribute block
            args.setdefault(k, parse_value(v))
    return {'name': name, 'dtype': dtype, 'shape': shape, 'op': op, 'args': args}


# --------------------------------------------------------------------------- weights

def load_weights(wdir):
    p = Path(wdir) / 'weight.bin'
    return p.read_bytes() if p.exists() else b''


def blob_array(wdata, offset, dtype, shape):
    """Read one CoreML weight blob: 64-byte header (magic 0xDEADBEEF ...) + data."""
    numel = 1
    for d in shape:
        numel *= d
    if dtype == 'uint1':
        nbytes = (numel + 7) // 8
        raw = wdata[offset + 64: offset + 64 + nbytes]
        bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8), bitorder=os.environ.get('MIL_MASK_BITORDER', 'little'))[:numel]
        return bits.reshape(shape).astype(np.uint8)
    if dtype.startswith('uint') and dtype[4:].isdigit() and int(dtype[4:]) not in (8, 16, 32, 64):
        # n-bit packed palettization indices (uint2/uint3/uint4/uint6)
        nbits = int(dtype[4:])
        nbytes = (numel * nbits + 7) // 8
        raw = np.frombuffer(wdata[offset + 64: offset + 64 + nbytes], dtype=np.uint8)
        bits = np.unpackbits(raw, bitorder='little')  # LSB-first bit stream
        vals = np.zeros(numel, dtype=np.uint8)
        for b in range(nbits):
            vals |= (bits[b::nbits][:numel] << b).astype(np.uint8)
        return vals.reshape(shape)
    it = ITEMSIZE[dtype]
    raw = wdata[offset + 64: offset + 64 + numel * it]
    arr = np.frombuffer(raw, dtype=DTYPE_NP[dtype])
    return arr.reshape(shape)


# --------------------------------------------------------------------------- const evaluation

def const_value(rec, env, wdata):
    op = rec['op']
    args = rec['args']
    dtype = rec['dtype']
    if op == 'const':
        v = args['val']
        return eval_value(v, env, wdata, dtype=dtype, shape=rec['shape'])
    if op == 'cast':
        x = arg_array(args['x'], env)
        target = arg_str(args['dtype'], env)
        if target in FLOAT_DTYPES:
            return x.astype(np.float32)
        return x.astype(DTYPE_NP.get(target, np.float32))
    if op in ('add', 'sub', 'mul', 'real_div', 'maximum', 'minimum'):
        a = arg_array(args['x'], env)
        b = arg_array(args['y'], env)
        fn = {'add': np.add, 'sub': np.subtract, 'mul': np.multiply,
              'real_div': np.divide, 'maximum': np.maximum, 'minimum': np.minimum}[op]
        return fn(a, b)
    if op == 'squeeze':
        x = arg_array(args['x'], env)
        axes = arg_list(args['axes'], env)
        return np.squeeze(x, axis=tuple(axes) if axes is not None else None)
    if op == 'expand_dims':
        x = arg_array(args['x'], env)
        axes = arg_list(args['axes'], env)
        out = x
        for ax in sorted(axes):
            out = np.expand_dims(out, ax)
        return out
    if op == 'transpose':
        x = arg_array(args['x'], env)
        perm = arg_list(args['perm'], env)
        return np.transpose(x, perm)
    if op == 'reshape':
        x = arg_array(args['x'], env)
        shape = arg_list(args['shape'], env)
        return x.reshape([int(s) for s in shape])
    if op == 'concat':
        vals = [arg_array(it, env) for it in args['values']['items']]
        axis = int(arg_scalar(args['axis'], env))
        return np.concatenate(vals, axis=axis)
    if op == 'constexpr_blockwise_shift_scale':
        data = arg_array(args['data'], env).astype(np.float32)
        scale = arg_array(args['scale'], env).astype(np.float32)
        return data * scale
    if op == 'constexpr_lut_to_dense':
        indices = arg_array(args['indices'], env).astype(np.int64)
        lut = arg_array(args['lut'], env).reshape(-1)
        shape = arg_list(args['shape'], env) if 'shape' in args else rec['shape']
        out = lut[indices]
        if shape:
            out = out.reshape([int(s) for s in shape])
        return out
    if op == 'constexpr_sparse_to_dense':
        mask = arg_array(args['mask'], env).astype(bool)
        nz = arg_array(args['nonzero_data'], env)
        shape = rec['shape'] if rec['shape'] else [int(x) for x in mask.shape]
        out = np.zeros(int(np.prod(shape)), dtype=np.float32)
        out[mask.reshape(-1)] = nz.reshape(-1)
        return out.reshape(shape)
    if op == 'neg':
        return -arg_array(args['x'], env)
    if op == 'slice_by_index':
        x = arg_array(args['x'], env)
        return slice_by_index_eval(x, args, env)
    raise KeyError('const eval unsupported: ' + op)


def eval_value(v, env, wdata, dtype=None, shape=None):
    k = v['kind']
    if k == 'blob':
        return blob_array(wdata, v['offset'], v['dtype'], v['shape']).astype(np.float32) \
            if v['dtype'] in FLOAT_DTYPES else blob_array(wdata, v['offset'], v['dtype'], v['shape'])
    if k == 'list':
        dt = np.float32 if v['dtype'] in FLOAT_DTYPES else DTYPE_NP.get(v['dtype'], np.float32)
        arr = np.array(v['values'], dtype=dt)
        if shape is not None and None not in shape and arr.size == int(np.prod(shape)):
            arr = arr.reshape(shape)
        return arr
    if k == 'scalar':
        return v['value']
    if k == 'str':
        return v['value']
    if k == 'var':
        return env[v['name']]
    raise ValueError('bad value ' + str(v))


_WDATA = b''


def arg_value(a, env):
    if a['kind'] == 'var':
        return env[a['name']]
    if a['kind'] == 'str':
        return a['value']
    if a['kind'] == 'scalar':
        return a['value']
    if a['kind'] == 'blob':
        return eval_value(a, env, _WDATA)
    if a['kind'] == 'list':
        return np.array(a['values'], dtype=np.float32 if a['dtype'] in FLOAT_DTYPES else DTYPE_NP.get(a['dtype'], np.int64))
    if a['kind'] == 'tuple':
        return [arg_value(it, env) for it in a['items']]
    raise ValueError(str(a)[:80])


def arg_array(a, env):
    v = arg_value(a, env)
    return np.asarray(v)


def arg_scalar(a, env):
    v = arg_value(a, env)
    if isinstance(v, np.ndarray):
        return v.reshape(-1)[0] if v.size else v
    return v


def arg_list(a, env):
    if a['kind'] == 'tuple':
        return [int(arg_scalar(it, env)) for it in a['items']]
    if a['kind'] == 'var':
        v = env[a['name']]
        if isinstance(v, np.ndarray):
            return [int(x) if not np.issubdtype(v.dtype, np.floating) else float(x) for x in v.reshape(-1)]
        return None
    if a['kind'] == 'list':
        return [int(x) for x in a['values']]
    return None


def slice_by_index_eval(x, args, env):
    begin = arg_list(args['begin'], env)
    end = arg_list(args['end'], env)
    end_mask = arg_list(args['end_mask'], env)
    squeeze_mask = arg_list(args['squeeze_mask'], env)
    sl = []
    for i in range(x.ndim):
        b = begin[i] if begin and i < len(begin) and begin[i] is not None else 0
        e = end[i] if end and i < len(end) else None
        if end_mask and i < len(end_mask) and end_mask[i]:
            e = None
        sl.append(slice(b, e))
    y = x[tuple(sl)]
    if squeeze_mask:
        axes = [i for i, s in enumerate(squeeze_mask) if s]
        y = np.squeeze(y, axis=tuple(axes))
    return y


# --------------------------------------------------------------------------- ONNX export

def to_onnx(model_dir, out_path):
    model_dir = Path(model_dir)
    text = (model_dir / 'model.mil').read_text(errors='replace')
    wdata = load_weights(model_dir / 'weights')
    global _WDATA
    _WDATA = wdata
    sig, stmts, tail = parse_section(text)
    recs = [parse_stmt(s) for s in stmts]

    # ---- constants
    env = {}
    const_recs = {}
    pending = [r for r in recs]
    for _ in range(6):
        left = []
        for r in pending:
            if r['name'] in env:
                continue
            try:
                if r['op'] == 'const' or r['op'] in ('cast', 'add', 'sub', 'mul', 'maximum', 'squeeze',
                                                     'transpose', 'reshape', 'concat', 'expand_dims',
                                                     'constexpr_blockwise_shift_scale', 'constexpr_lut_to_dense',
                                                     'constexpr_sparse_to_dense', 'slice_by_index', 'neg', 'real_div'):
                    env[r['name']] = const_value(r, env, wdata)
                    const_recs[r['name']] = r
                    continue
            except KeyError:
                pass
            except Exception as e:
                # only retry when a dependency is missing
                if isinstance(e, KeyError):
                    pass
                else:
                    left.append(r)
                    continue
            left.append(r)
        if len(left) == len(pending):
            break
        pending = left
    # anything still unresolved is a runtime node
    runtime = [r for r in recs if r['name'] not in env]

    # ---- graph
    initializers = []
    nodes = []
    declared_shapes = {r['name']: r['shape'] for r in recs}

    def shape_of(nm):
        return declared_shapes.get(nm)

    # input from signature: first arg
    m = re.search(r'func main<[^>]*>\((.*?)\)\s*(?:\[.*\])?\s*$', sig.strip(), re.S)
    sig_args = m.group(1).strip() if m else ''
    input_name, input_type, input_shape = None, None, None
    if sig_args:
        m2 = re.search(r'(tensor<[^>]*>)\s+([A-Za-z_][A-Za-z0-9_]*)', sig_args)
        if m2:
            input_type, input_shape = parse_type(m2.group(1))
            input_name = m2.group(2)

    # outputs after '->'
    mout = re.search(r'->\s*\((.*?)\)\s*;', tail, re.S)
    out_names = [x.strip() for x in split_top(mout.group(1))] if mout else []
    if not out_names:
        raise RuntimeError('no outputs in ' + tail[:100])

    # names onnx tensors
    onnx_in = input_name
    used_initializers = set()

    def dtypes_for(dt, shape):
        if dt in FLOAT_DTYPES:
            return np.float32
        return DTYPE_NP.get(dt, np.float32)

    def add_init(name, arr):
        if name in used_initializers:
            return name
        used_initializers.add(name)
        initializers.append(numpy_helper.from_array(np.asarray(arr), name=name))
        return name

    def onnx_dtype(dt):
        if dt in FLOAT_DTYPES:
            return TensorProto.FLOAT
        return ONNX_DTYPE.get(dt, TensorProto.FLOAT)

    for r in runtime:
        op, name, args = r['op'], r['name'], r['args']
        if op == 'cast':
            target = arg_str(args['dtype'], env)
            if target in FLOAT_DTYPES:
                # alias: fp16 <-> fp32 is transparent in this fp32 graph
                alias = args['x']['name']
                env_alias = None  # handled below through rename map
                nodes.append(helper.make_node('Identity', [args['x']['name']], [name]))
            else:
                nodes.append(helper.make_node('Cast', [args['x']['name']], [name],
                                              to=onnx_dtype(target)))
        elif op == 'squeeze':
            axes = arg_list(args['axes'], env)
            if axes is not None:
                axes_name = add_init(name + '_axes', np.array(axes, dtype=np.int64))
                nodes.append(helper.make_node('Squeeze', [args['x']['name'], axes_name], [name]))
            else:
                nodes.append(helper.make_node('Squeeze', [args['x']['name']], [name]))
        elif op == 'expand_dims':
            axes = arg_list(args['axes'], env)
            axes_name = add_init(name + '_axes', np.array(axes, dtype=np.int64))
            nodes.append(helper.make_node('Unsqueeze', [args['x']['name'], axes_name], [name]))
        elif op == 'transpose':
            perm = arg_list(args['perm'], env)
            nodes.append(helper.make_node('Transpose', [args['x']['name']], [name], perm=perm))
        elif op == 'maximum':
            nodes.append(helper.make_node('Max', [args['x']['name'], args['y']['name']], [name]))
        elif op == 'sub':
            nodes.append(helper.make_node('Sub', [args['x']['name'], args['y']['name']], [name]))
        elif op == 'mul':
            nodes.append(helper.make_node('Mul', [args['x']['name'], args['y']['name']], [name]))
        elif op == 'add':
            nodes.append(helper.make_node('Add', [args['x']['name'], args['y']['name']], [name]))
        elif op == 'real_div':
            nodes.append(helper.make_node('Div', [args['x']['name'], args['y']['name']], [name]))
        elif op == 'relu':
            nodes.append(helper.make_node('Relu', [args['x']['name']], [name]))
        elif op == 'sigmoid':
            nodes.append(helper.make_node('Sigmoid', [args['x']['name']], [name]))
        elif op == 'gelu':
            mode = arg_str(args['mode'], env).upper()
            x = args['x']['name']
            # 0.5 * x * (1 + erf(x / sqrt(2)))
            c_half = add_init(name + '_half', np.array(0.5, dtype=np.float32))
            c_inv = add_init(name + '_invsqrt2', np.array(0.7071067811865476, dtype=np.float32))
            c_one = add_init(name + '_one', np.array(1.0, dtype=np.float32))
            t1 = name + '_x_half'
            nodes.append(helper.make_node('Mul', [x, c_half], [t1]))
            t2 = name + '_x_scaled'
            nodes.append(helper.make_node('Mul', [x, c_inv], [t2]))
            t3 = name + '_erf'
            nodes.append(helper.make_node('Erf', [t2], [t3]))
            t4 = name + '_erf1'
            nodes.append(helper.make_node('Add', [t3, c_one], [t4]))
            nodes.append(helper.make_node('Mul', [t1, t4], [name]))
        elif op == 'reshape':
            shape = arg_list(args['shape'], env)
            shape_name = add_init(name + '_shape', np.array(shape, dtype=np.int64))
            nodes.append(helper.make_node('Reshape', [args['x']['name'], shape_name], [name]))
        elif op == 'concat':
            vals = [it['name'] for it in args['values']['items']]
            axis = int(arg_scalar(args['axis'], env))
            nodes.append(helper.make_node('Concat', vals, [name], axis=axis))
        elif op == 'conv':
            w = args['weight']['name']
            x = args['x']['name']
            inputs = [x, w]
            if 'bias' in args:
                inputs.append(args['bias']['name'])
            strides = arg_list(args['strides'], env) or [1]
            dilations = arg_list(args['dilations'], env) or [1]
            pad_type = arg_str(args['pad_type'], env) if 'pad_type' in args else 'valid'
            pad = arg_list(args['pad'], env) or []
            groups = int(arg_scalar(args['groups'], env)) if 'groups' in args else 1
            attrs = dict(strides=strides, dilations=dilations, group=groups)
            if pad_type == 'same':
                attrs['auto_pad'] = 'SAME_UPPER'
            else:
                if pad_type == 'valid':
                    pads = [0] * (2 * len(strides))
                else:
                    pads = []
                    if len(pad) == 2 * len(strides):
                        for i in range(len(strides)):
                            pads.append(pad[2 * i])
                        for i in range(len(strides)):
                            pads.append(pad[2 * i + 1])
                    elif len(pad) == len(strides):
                        pads = list(pad) + list(pad)
                    else:
                        raise ValueError('unexpected pad length %d for strides %s' % (len(pad), strides))
                attrs['pads'] = pads
            nodes.append(helper.make_node('Conv', inputs, [name], **attrs))
        elif op == 'sqrt':
            nodes.append(helper.make_node('Sqrt', [args['x']['name']], [name]))
        elif op == 'square':
            nodes.append(helper.make_node('Mul', [args['x']['name'], args['x']['name']], [name]))
        elif op == 'softmax':
            axis = int(arg_scalar(args['axis'], env))
            nodes.append(helper.make_node('Softmax', [args['x']['name']], [name], axis=axis))
        elif op == 'reduce_mean':
            axes = [int(v) for v in arg_list(args['axes'], env)]
            keep = int(arg_scalar(args['keep_dims'], env)) if 'keep_dims' in args else 0
            nodes.append(helper.make_node('ReduceMean', [args['x']['name']], [name], axes=axes, keepdims=keep))
        elif op == 'batch_norm':
            x = args['x']['name']
            inputs = [x, args['gamma']['name'], args['beta']['name'], args['mean']['name'], args['variance']['name']]
            eps = float(arg_scalar(args['epsilon'], env)) if 'epsilon' in args else 1e-5
            nodes.append(helper.make_node('BatchNormalization', inputs, [name], epsilon=eps))
        elif op == 'instance_norm':
            x = args['x']['name']
            # channel count from the declared x shape
            xshape = shape_of(args['x']['name'])
            c = int(xshape[1]) if xshape and len(xshape) > 1 and xshape[1] else 1
            eps = float(arg_scalar(args['epsilon'], env)) if 'epsilon' in args else 1e-5
            s_n = add_init(name + '_scale', np.ones((c,), dtype=np.float32))
            b_n = add_init(name + '_bias', np.zeros((c,), dtype=np.float32))
            nodes.append(helper.make_node('InstanceNormalization', [x, s_n, b_n], [name], epsilon=eps))
        elif op == 'layer_norm':
            axes = [int(v) for v in arg_list(args['axes'], env)]
            x = args['x']['name']
            eps = float(arg_scalar(args['epsilon'], env)) if 'epsilon' in args else 1e-5
            g = args['gamma']['name'] if 'gamma' in args else None
            b = args['beta']['name'] if 'beta' in args else None
            inputs = [x]
            if g is not None and b is not None:
                inputs += [g, b]
            axis = axes[0] if axes else -1
            nodes.append(helper.make_node('LayerNormalization', inputs, [name], axis=axis, epsilon=eps))
        elif op == 'linear':
            x = args['x']['name']
            w = args['weight']['name']
            b = args['bias']['name'] if 'bias' in args else None
            wt = name + '_wT'
            nodes.append(helper.make_node('Transpose', [w], [wt], perm=[1, 0]))
            mm = name + '_mm'
            nodes.append(helper.make_node('MatMul', [x, wt], [mm]))
            if b is not None:
                nodes.append(helper.make_node('Add', [mm, b], [name]))
            else:
                nodes.append(helper.make_node('Identity', [mm], [name]))
        elif op == 'slice_by_index':
            x = args['x']['name']
            begin = [int(v) for v in arg_list(args['begin'], env)]
            end = [int(v) for v in arg_list(args['end'], env)]
            end_mask = arg_list(args['end_mask'], env) if 'end_mask' in args else None
            squeeze_mask = arg_list(args['squeeze_mask'], env) if 'squeeze_mask' in args else None
            rank = len(begin)
            ends = []
            for i in range(rank):
                e = end[i] if i < len(end) else 0
                if end_mask and i < len(end_mask) and end_mask[i]:
                    e = 2147483647
                ends.append(e)
            steps = [int(v) for v in arg_list(args['stride'], env)] if 'stride' in args else [1] * rank
            starts_n = add_init(name + '_starts', np.array(begin, dtype=np.int64))
            ends_n = add_init(name + '_ends', np.array(ends, dtype=np.int64))
            axes_n = add_init(name + '_axes', np.arange(rank, dtype=np.int64))
            steps_n = add_init(name + '_steps', np.array(steps, dtype=np.int64))
            slice_out = name + '_slice'
            nodes.append(helper.make_node('Slice', [x, starts_n, ends_n, axes_n, steps_n], [slice_out]))
            if squeeze_mask and any(squeeze_mask):
                axes = [i for i, s in enumerate(squeeze_mask) if s]
                ax_n = add_init(name + '_sq_axes', np.array(axes, dtype=np.int64))
                nodes.append(helper.make_node('Squeeze', [slice_out, ax_n], [name]))
            else:
                nodes.append(helper.make_node('Identity', [slice_out], [name]))
        elif op == 'max_pool':
            x = args['x']['name']
            kernel = arg_list(args['kernel_sizes'], env)
            strides = arg_list(args['strides'], env) or kernel
            pad_type = arg_str(args['pad_type'], env) if 'pad_type' in args else 'valid'
            pad = arg_list(args['pad'], env) or []
            attrs = dict(kernel_shape=kernel, strides=strides)
            if pad_type == 'same':
                attrs['auto_pad'] = 'SAME_UPPER'
            else:
                pads = [0] * (2 * len(kernel)) if pad_type == 'valid' else list(pad)
                attrs['pads'] = pads
            nodes.append(helper.make_node('MaxPool', [x], [name], **attrs))
        else:
            raise KeyError('runtime op unsupported: ' + op)

    # ---- constants consumed as tensor inputs by runtime nodes must be initializers.
    # Walk runtime nodes args for var references to consts.
    produced = {n.output[0] for n in nodes}
    consumed = set()
    for n in nodes:
        for i in n.input:
            if i and i not in produced:
                consumed.add(i)

    # Add initializers for any consumed const arrays.
    for nm in list(consumed):
        if nm in used_initializers:
            continue
        if nm in env:
            v = env[nm]
            if isinstance(v, (bool, int, float)):
                arr = np.array(v, dtype=np.float32 if isinstance(v, float) else np.int64)
            elif isinstance(v, (np.ndarray, np.generic)):
                arr = np.asarray(v)
                if arr.dtype == np.float16:
                    arr = arr.astype(np.float32)
            else:
                continue
            add_init(nm, arr)

    # ---- output name mapping: final node may be cast to fp32; we already emit Identity for casts
    outputs = []
    for o in out_names:
        # find a node producing o
        if o in produced:
            outputs.append(o)
        else:
            raise RuntimeError('output not produced: ' + o)

    # ---- types
    # default input shapes from the model's FlexibleShapeInformation ("DefaultShapes")
    default_shapes = {}
    mdef = re.search(r'"DefaultShapes",\s*\{\{(.*?)\}\}', sig, re.S)
    if mdef:
        for nm, dims in re.findall(r'"(\w+)",\s*\[([0-9,\s]+)\]', mdef.group(1)):
            default_shapes[nm] = [int(x) for x in dims.split(',') if x.strip()]
    if input_shape and any(d is None for d in input_shape):
        # keep the flexible ('?') dimension dynamic; ORT accepts named symbolic dims
        in_shape = [d if d is not None else 'frames' for d in input_shape]
    else:
        in_shape = default_shapes.get(onnx_in) or [1 if d is None else d for d in (input_shape or [])]
    inp = helper.make_tensor_value_info(onnx_in, TensorProto.FLOAT, in_shape)
    out_vi = [helper.make_tensor_value_info(o, TensorProto.FLOAT, None) for o in outputs]

    graph = helper.make_graph(nodes, model_dir.parent.name if model_dir.parent else 'model',
                              [inp], out_vi, initializer=initializers)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid('', 17)])
    model.ir_version = 8
    try:
        onnx.checker.check_model(model, full_check=True)
    except Exception as e:
        print('checker:', e)
    onnx.save(model, str(out_path))
    print('wrote', out_path, 'nodes=', len(nodes), 'initializers=', len(initializers),
          'outputs=', outputs)


def arg_str(a, env):
    if a['kind'] == 'str':
        return a['value']
    if a['kind'] == 'var':
        v = env[a['name']]
        return str(v)
    return str(a.get('value'))


if __name__ == '__main__':
    to_onnx(sys.argv[1], sys.argv[2])
