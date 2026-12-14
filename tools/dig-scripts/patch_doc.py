
p='dig-tonality.md'
T=chr(96)
lines=open(p,encoding='utf-8').read().split('\n')
out=[]
i=0
def b(s): return s.replace('~',T)
new_block = [
 b('**交叉调式路径** ~0x2c0b50d8c~：'),
 b('~~~asm'),
 b('2c0b50d90: bl  circleIndex(out); bl ef8      ; ef8 = "cmp(flag,1)"：Z=1 表示该 tonic 不在表里'),
 b('2c0b50d98: b.eq 0x2c0b50db4                  ; i1 无效 -> db4（混合调式下必落到 3）'),
 b('2c0b50da8: bl  circleIndex(in);  bl ef8'),
 b('2c0b50dac: ccmp x21, x0, #0x0, ne            ; 条件不成立(flag2==1)时 flags=0 -> Z=0'),
 b('2c0b50db0: b.eq 0x2c0b50e24                  ; i1==i2 -> 1(similar)'),
 b('                                              ; 其余 -> db4 -> 3'),
 b('~~~'),
 b('即：**两端都必须能在表里找到；五度圈位置相同 -> similar(1)，否则 incompatible(3)**（与 macOS 端口 ~if (a<0||b<0) return 3~ 一致）。'),
 '',
]
while i < len(lines):
    if lines[i].startswith('**交叉调式路径**'):
        j=i+1
        while j < len(lines) and not lines[j].startswith('**相邻判定**'):
            j+=1
        out.extend(new_block)
        i=j
        continue
    if lines[i].startswith('4. §3 交叉调式路径'):
        out.append(b('4. ~0x2c0b50ef8~ 是个"返回 flag、并用最后一条 ~cmp~ 留 flags"的非常规小函数（~bl~ 后紧跟 ~b.eq~）；已按 A64 ~ccmp~ 的"条件不成立则 flags=imm"语义核实：两端都在表里且圈位相同才是 similar，否则 3，与 macOS 端口一致。'))
        i+=1
        continue
    out.append(lines[i]); i+=1
open(p,'w',encoding='utf-8').write('\n'.join(out))
print('done')
