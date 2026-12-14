p='dig-tonality.md'
lines=open(p,encoding='utf-8').read().split('\n')
insert='**（→ 第三轮已钉死读写链，见 §11）**'
for i,l in enumerate(lines):
    if insert in l:
        l=l.replace(insert,'')
        lines[i]=l.rstrip()+' **（→ 见 §11 T13）**'
        break
open(p,'w',encoding='utf-8').write('\n'.join(lines))
print('ok')
