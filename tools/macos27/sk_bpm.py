import re
# grep cstring strings for bpm/beat_length and MappedAutomation enum cases
for line in open('/tmp/sk_all.txt'):
    va, sec, s = line.rstrip('\n').split('\t', 2)
    if sec in ('__TEXT/__cstring', '__TEXT/__const') and any(k in s for k in ('bpm', 'beat', 'Beat', 'dynamic', 'normalized', 'relative', 'offset')):
        print(va, sec, s[:100])
