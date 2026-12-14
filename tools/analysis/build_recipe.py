import json, os
FW = '/home/ubuntu/ios27.2/System/Library/PrivateFrameworks/_SonicKit_MusicKit.framework'
d = json.load(open(os.path.join(FW, 'TransitionStyles.json')))
graph = open(os.path.join(FW, 'DSPGraph.dspg')).read()
B = chr(96)

def v(x):
    if isinstance(x, dict):
        return x.get('default', x)
    return x

def t(x):
    if isinstance(x, dict):
        if 'relative' in x:
            r = x['relative']
            o = x.get('offsetInSeconds')
            return ('rel%s' % r) + ((' %+gs' % o) if o else '')
        dd = x.get('default')
        if isinstance(dd, dict) and 'relative' in dd:
            return 'rel%s' % dd['relative']
        return str(dd)
    return str(x)

def auto(a):
    return '%s %s->%s (%s)' % (a.get('parameterId'), v(a.get('startValue', {})), v(a.get('endValue', {})), a.get('interpolation'))

L = []
def p(s=''): L.append(s)
p('# AutoMix / Smart Transitions —— 完整配方')
p('')
p('来源：' + B + '/System/Library/PrivateFrameworks/_SonicKit_MusicKit.framework/' + B)
p('（' + B + 'TransitionStyles.json' + B + ' 24 条样式 + ' + B + 'DSPGraph.dspg' + B + ' 信号链），代码符号来自 ' + B + 'SonicKit' + B + ' / ' + B + 'MediaPlaybackCore' + B + ' 的 dyld 缓存镜像。')
p('')
p('## 1. 信号链（DSPGraph.dspg，graphName SmartTransitions）')
p('')
p(B*3)
p(graph.strip())
p(B*3)
p('')
p('## 2. 可被自动化的参数')
p('')
params = {}
for it in d:
    ins = it.get('instructions') or {}
    for side in ('outgoing', 'incoming'):
        for g in ins.get(side) or []:
            for a in g.get('automations') or []:
                params.setdefault(a.get('parameterId'), set()).add(g.get('name'))
for k in sorted(params):
    p('- ' + B + str(k) + B + '  （挂在 ' + ', '.join(sorted(params[k])) + '）')
p('')
interps = sorted({a.get('interpolation') for it in d for side in ('outgoing','incoming') for g in (it.get('instructions') or {}).get(side) or [] for a in g.get('automations') or []})
p('插值曲线：' + ', '.join(B + str(i) + B for i in interps))
p('')
p('## 3. 24 种过渡样式')
p('')
p('| id | 名称 | offset | outgoing | incoming |')
p('|---|---|---|---|---|')
for it in d:
    ins = it.get('instructions') or {}
    def cell(side):
        out = []
        for g in ins.get(side) or []:
            pl = g.get('placement') or {}
            seg = '%s @%s->%s' % (g.get('name'), t(pl.get('start', {})), t(pl.get('end', {})))
            for a in g.get('automations') or []:
                seg += '<br>' + auto(a)
            out.append(seg)
        return '<br>'.join(out) or '-'
    off = it.get('offset')
    p('| %s | %s | %s | %s | %s |' % (it.get('id'), it.get('name'),
        ('rel%s%+gs' % (off['relative'], off.get('offsetInSeconds') or 0)) if off else '-',
        cell('outgoing'), cell('incoming')))
p('')
p('## 4. 门控与降级规则')
p('')
p('- TransitionInfo 由 MediaAPI 下发：' + B + '[TransitionInfo] Executed MediaAPI network request for transition info - adamID: %s, contentID: %s' + B + '，并带 ' + B + 'TransitionInfoStorage' + B + ' 本地缓存')
p('- 任一端「timing accuracy issues」→ 不允许过渡')
p('- 两端都不是订阅内容 → 降级为 ' + B + '.fallback' + B)
p('- 空间音频资产缺 edit list → 降级为 ' + B + '.crossFadeWithEffects' + B)
p('- 算法复杂度必须 <= criteria 的 maximum complexity，否则该算法被排除')
p('- 时长不确定按 ' + B + 'Confidence in duration' + B + ' 分级（High: delta < 阈值；None: delta >= 阈值）')
p('')
p('## 5. 调度与时长')
p('')
for s in ['defaultMaximumTransitionDuration', 'TransitionSchedulingPolicyStepDuration', 'alignmentDurationLimitInMilliseconds']:
    p('- ' + B + s + B)
p('- ' + B + 'ContinuousTransitionScheduler' + B + ' / ' + B + 'SteppedTransitionScheduler' + B)
p('- TransitionPlanner 输入 ' + B + 'Criteria' + B + ' + ' + B + 'Configuration' + B + '，输出 ' + B + 'TransitionPlacement' + B + ' + ' + B + 'TransitionTimeMap' + B)
p('')
outp = '/home/ubuntu/Documents/deepseek-harness/default-workspace/automix-recipe.md'
open(outp, 'w').write('\n'.join(L))
print('written', len(L), 'lines |', len(d), 'styles |', len(params), 'params |', len(interps), 'curves')
