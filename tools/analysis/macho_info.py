import struct, sys, json

p = sys.argv[1]
d = open(p, 'rb').read()
print('file:', p, 'size:', len(d))

MAGIC = {0xfeedface: 'MH_MAGIC', 0xfeedfacf: 'MH_MAGIC_64',
         0xcefaedfe: 'MH_CIGAM', 0xcffaedfe: 'MH_CIGAM_64',
         0xcafebabe: 'FAT', 0xbebafeca: 'FAT_CIGAM'}
m = struct.unpack('>I', d[:4])[0]
print('magic: 0x%08x %s' % (m, MAGIC.get(m, '?')))

off = 0
if m in (0xcafebabe, 0xbebafeca):
    nfat = struct.unpack('>I', d[4:8])[0]
    print('fat archs:', nfat)
    for i in range(nfat):
        cpu, sub, o, sz, al = struct.unpack('>5I', d[8 + i*20: 28 + i*20])
        print('  arch %d cputype=%d cpusubtype=%d offset=%d size=%d' % (i, cpu, sub, o, sz))
    off = struct.unpack('>5I', d[8:28])[2]

magic, cputype, cpusub, filetype, ncmds, sizeofcmds, flags = struct.unpack('<7I', d[off:off+28])
reserved = struct.unpack('<I', d[off+28:off+32])[0] if magic == 0xfeedfacf else 0
print('cputype=%d cpusubtype=%d filetype=%d ncmds=%d sizeofcmds=%d flags=0x%x' % (cputype, cpusub, filetype, ncmds, sizeofcmds, flags))

LC = {0x1d: 'LC_CODE_SIGNATURE', 0x2c: 'LC_ENCRYPTION_INFO_64', 0x21: 'LC_ENCRYPTION_INFO',
      0x32: 'LC_BUILD_VERSION', 0x24: 'LC_VERSION_MIN_IPHONEOS', 0x2: 'LC_SYMTAB',
      0x80000022: 'LC_DYLD_INFO_ONLY', 0x80000028: 'LC_MAIN', 0x19: 'LC_SEGMENT_64',
      0xc: 'LC_LOAD_DYLIB', 0x8000001f: 'LC_SEGMENT_SPLIT_INFO', 0x26: 'LC_FUNCTION_STARTS',
      0x29: 'LC_DATA_IN_CODE', 0x1b: 'LC_UUID', 0x33: 'LC_DYLD_EXPORTS_TRIE',
      0x80000034: 'LC_DYLD_CHAINED_FIXUPS', 0x0: 'LC_REQ_DYLD/0'}

p2 = off + 32 if magic == 0xfeedfacf else off + 28
sections = []
segs = []
dylibs = []
for _ in range(ncmds):
    cmd, cmdsize = struct.unpack('<II', d[p2:p2+8])
    name = LC.get(cmd, hex(cmd))
    if cmd in (0x19,):
        segname = d[p2+8:p2+24].split(b'\0')[0].decode()
        vmaddr, vmsize, fileoff, filesize = struct.unpack('<4Q', d[p2+24:p2+56])
        nsects = struct.unpack('<I', d[p2+64:p2+68])[0]
        segs.append((segname, vmsize, fileoff, filesize, nsects))
        q = p2 + 72
        for _s in range(nsects):
            sname = d[q:q+16].split(b'\0')[0].decode()
            sgname = d[q+16:q+32].split(b'\0')[0].decode()
            addr, size = struct.unpack('<2Q', d[q+32:q+48])
            foff = struct.unpack('<I', d[q+48:q+52])[0]
            sections.append((sgname, sname, addr, size, foff))
            q += 80
    elif cmd in (0x2c, 0x21):
        cryptoff, cryptsize, cryptid = struct.unpack('<3I', d[p2+8:p2+20])
        print('>>> LC_ENCRYPTION_INFO_64: cryptid=%d cryptoff=%d cryptsize=%d' % (cryptid, cryptoff, cryptsize))
    elif cmd == 0x32:
        platform, minos, sdk, ntools = struct.unpack('<4I', d[p2+8:p2+24])
        plat = {1:'macOS',2:'iOS',3:'tvOS',4:'watchOS',6:'macCatalyst',7:'iOS-sim',11:'visionOS'}.get(platform, platform)
        f = lambda v: '%d.%d.%d' % ((v>>16)&0xffff, (v>>8)&0xff, v&0xff)
        print('>>> LC_BUILD_VERSION: platform=%s minos=%s sdk=%s' % (plat, f(minos), f(sdk)))
    elif cmd == 0x24:
        v, s = struct.unpack('<2I', d[p2+8:p2+16])
        print('>>> LC_VERSION_MIN_IPHONEOS: %d.%d.%d' % ((v>>16)&0xffff, (v>>8)&0xff, v&0xff))
    elif cmd == 0x2:
        symoff, nsyms, stroff, strsize = struct.unpack('<4I', d[p2+8:p2+24])
        print('>>> LC_SYMTAB: nsyms=%d strsize=%d' % (nsyms, strsize))
    elif cmd == 0xc:
        o = struct.unpack('<I', d[p2+8:p2+12])[0]
        dylibs.append(d[p2+o:p2+cmdsize].split(b'\0')[0].decode(errors='replace'))
    elif cmd in (0x80000028,):
        e, ss = struct.unpack('<2Q', d[p2+8:p2+24])
        print('>>> LC_MAIN entryoff=%d stacksize=%d' % (e, ss))
    elif cmd == 0x1d:
        o, s = struct.unpack('<2I', d[p2+8:p2+16])
        print('>>> LC_CODE_SIGNATURE: off=%d size=%d' % (o, s))
    p2 += cmdsize

print('\nsegments:')
for s in segs:
    print('  %-12s vmsize=%-10d fileoff=%-9d filesize=%-9d nsects=%d' % s)
print('\nswift sections:')
for sg, sn, a, sz, fo in sections:
    if 'swift' in sn:
        print('  %s,%s size=%d' % (sg, sn, sz))
print('\nobjc sections:')
for sg, sn, a, sz, fo in sections:
    if sn.startswith('__objc'):
        print('  %s,%s size=%d' % (sg, sn, sz))
print('\nother notable sections:')
for sg, sn, a, sz, fo in sections:
    if sn in ('__cstring', '__const', '__text', '__stubs', '__got', '__objc_classname'):
        print('  %s,%s size=%d' % (sg, sn, sz))
print('\ndylibs (%d):' % len(dylibs))
for x in dylibs[:40]:
    print('  ', x)
