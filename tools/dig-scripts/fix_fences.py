
p='dig-tonality.md'
T=chr(96)
s=open(p,encoding='utf-8').read()
s=s.replace('\n'+T+'@','\n'+T+T+T)
open(p,'w',encoding='utf-8').write(s)
print('fixed, fences now:', s.count('\n'+T+T+T))
