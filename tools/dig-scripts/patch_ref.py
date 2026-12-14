p='dig-tonality.md'
s=open(p,encoding='utf-8').read()
key='`start`/`end` 服务于“跨段连续性/报告”（TransitionInfo、诊断日志），而不是分数。'
if key in s:
    s=s.replace(key, key+'**（→ 第三轮已钉死读写链，见 §11）**',1)
    open(p,'w',encoding='utf-8').write(s)
    print('patched')
else:
    print('key not found; leaving as is')
