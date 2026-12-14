p='dig-scoring.md'
s=open(p,encoding='utf-8').read()
anchor='targetBars = (candidate.barsSpecified==1) ? 8 : candidate.field(+0x18)'
note='\n> 置信度拆分：算术部分（/4、/target、三态 0.5/1/2）为 [已证实]；把 x20 解释为“beat 数”（而非小节数）为 [高置信]，依据是 ÷4 与默认 target=8 使 8 小节恰好得到 1.0。'
assert anchor in s
s=s.replace(anchor, anchor+note,1)
open(p,'w',encoding='utf-8').write(s)
print('ok')
