p='dig-scoring.md'
s=open(p,encoding='utf-8').read()
old='BM 族的 20/50/派（8/9/12）'
new='BM 族的 20/50/20（style 8/9/12）'
assert old in s, 'not found'
s=s.replace(old,new,1)
open(p,'w',encoding='utf-8').write(s)
print('fixed')
