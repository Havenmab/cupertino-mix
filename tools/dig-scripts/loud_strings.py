import re, sys
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
from xref import strings_in
rx=re.compile(sys.argv[1] if len(sys.argv)>1 else r'(?i)loudness')
for sec in ('__oslogstring','__reflstr','__cstring'):
    for va,t in strings_in(sec, rx):
        print('%#012x\t%s\t%s' % (va, sec, t[:160]))
