import re, sys
d = open(sys.argv[1], 'rb').read()
print('size', len(d))
for s in sorted(set(re.findall(rb'[ -~]{4,90}', d))):
    if b'tidoxmod' in s:
        print(s)
