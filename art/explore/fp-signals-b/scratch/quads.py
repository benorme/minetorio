import json
for n in('rail-signal','rail-chain-signal'):
    m=json.load(open('local/art-directions/fp-signals-b/models/%s.json'%n)); q={p['name']:sum(len(b['faces']) for b in p['boxes']) for p in m['parts']}
    print(n,'height',m['height'],q,'one shape',q['body']+q['lamp@0'],m['texture_size'])
