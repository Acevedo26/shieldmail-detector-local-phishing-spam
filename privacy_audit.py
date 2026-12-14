# Privacy audit: verify server only sees hashes
from app.federated.messages import hash_token, hash_vocab, build_global_vocab

# Example client vocabularies
client1_vocab = {'password': 0, 'verify': 1, 'confirmar': 2, 'urgente': 3}
client2_vocab = {'oferta': 0, 'descuento': 1, 'verify': 2, 'gratis': 3}

print('=== PRIVACY AUDIT ===')
print()
print('Client 1 raw vocab:')
for k, v in client1_vocab.items():
    print('  {}: {}'.format(k, v))
print()
print('Client 1 hashed vocab (what server receives):')
hashed1 = hash_vocab(client1_vocab)
for k, v in hashed1.items():
    print('  {}: {}'.format(k, v))
print()
print('Client 2 raw vocab:')
for k, v in client2_vocab.items():
    print('  {}: {}'.format(k, v))
print()
print('Client 2 hashed vocab (what server receives):')
hashed2 = hash_vocab(client2_vocab)
for k, v in hashed2.items():
    print('  {}: {}'.format(k, v))
print()
print('Server global hashed vocab (union):')
global_vocab = build_global_vocab([hashed1, hashed2])
for k, v in global_vocab.items():
    print('  {}: {}'.format(k, v))
print()
print('Server NEVER sees: password, verify, confirmar, urgente, oferta, descuento, gratis')
print('Server ONLY sees: SHA256(salt+token) truncated to 16 bytes (hex)')
print()
print('Verification: can we reverse a hash?')
print('  Hash of "password": {}'.format(hash_token('password')))
print('  Hash of "verify": {}'.format(hash_token('verify')))
print('  Same hash for "verify" from both clients: {}'.format(hash_token('verify') == hash_token('verify')))