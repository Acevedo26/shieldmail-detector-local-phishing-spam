# Test hashing reversibility - salt is in repo
from app.federated.messages import hash_token, DEFAULT_HASH_SALT

# Known salt
print('Salt:', DEFAULT_HASH_SALT)

# Candidate words from a phishing email
candidates = ['contraseña', 'verifica', 'actualizo', 'correctamente', 'tu', 'se', 'phishing', 'password', 'verify', 'urgent', 'click', 'here', 'account', 'login', 'bank', 'secure']

print()
print('Hash lookup table:')
for w in candidates:
    h = hash_token(w)
    print('  {:20s} -> {}'.format(w, h))

# Now if we see a hash in the global vocab, we can reverse it
print()
print('Reversibility demo:')
target_hash = hash_token('contraseña')
print('Hash of "contraseña": {}'.format(target_hash))
for w in candidates:
    if hash_token(w) == target_hash:
        print('Found match: {}'.format(w))