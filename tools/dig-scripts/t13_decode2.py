
import re, bisect
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
addr=re.compile(r'^([0-9a-f]+):')
pat_adrp=re.compile(r'adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_add=re.compile(r'add\s+x(\d+), x\1, #(0x[0-9a-f]+|\d+)')
targets={
 0x2c0c08e6c:'beginning', 0x2c0c08e76:'ending', 0x2c0c08e7d:'main(ck)',
 0x2c0c08e90:'percentDeviation',
 0x2c0c0aa03:'start', 0x2c0c0aa09:'main', 0x2c0c0aa0e:'end',
 0x2c0c0aa2e:'start', 0x2c0c0aa34:'main', 0x2c0c0aa39:'end',
 0x2c0c0aa59:'start', 0x2c0c0aa5f:'main', 0x2c0c0aa64:'end',
 0x2c0c0aa72:'start?', 0x2c0c0aa7d:'end?',
}
lo,hi=0x2c0b51da8,0x2c0b52428
page={}
for l in lines:
    m=addr.match(l)
    if not m: continue
    a=int(m.group(1),16)
    if not (lo<=a<hi): 
        if a>hi: break
        continue
    ma=pat_adrp.search(l)
    if ma: page[ma.group(1)]=int(ma.group(2),16); continue
    mb=pat_add.search(l)
    if mb and mb.group(1) in page:
        imm=int(mb.group(2),16) if mb.group(2).startswith('0x') else int(mb.group(2))
        tgt=page[mb.group(1)]+imm
        if tgt in targets: print('%#x  %s -> %s' % (a,l.split(':',1)[1].strip()[:50],targets[tgt]))
