from m import get_header
h = {'Content-Type': 'application/json'}
assert get_header(h, 'content-type') == 'application/json'
assert get_header(h, 'x', 'd') == 'd'
print('ok')
