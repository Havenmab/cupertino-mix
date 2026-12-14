import io
p='dig-tonality.md'
s=open(p,encoding='utf-8').read()
old='`strings | grep -i tonal` **完全为空**'
new='`strings -a` 过滤 tonal **完全为空**'
assert old in s
s=s.replace(old,new)
open(p,'w',encoding='utf-8').write(s)
print('ok')
