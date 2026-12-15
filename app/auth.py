import secrets
from time import time

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, exceptions, jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Comptes pédagogiques. Une clé éphémère pour le processus API local unique.
ACCOUNTS = {
    "employee": ("Jasmin-Labo-01", "Employee"),
    "manager": ("Sirocco-Labo-02", "Manager"),
}
_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
SIGNER = crypt.RSASigner(_key)
PUBLIC_KEY = _key.public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
)
AUDIENCE = "atlas-lab-api"
bearer = HTTPBearer(auto_error=False)


def login(username: str, password: str) -> dict:
    account = ACCOUNTS.get(username)
    if not account or not secrets.compare_digest(account[0].encode(), password.encode()):
        raise HTTPException(401, "Identifiants incorrects")
    issued = int(time())
    claims = {"sub": username, "iat": issued, "exp": issued + 45 * 60, "aud": AUDIENCE}
    token = jwt.encode(SIGNER, claims).decode("ascii")
    return {"access_token": token, "token_type": "bearer", "role": account[1]}


def current_role(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials:
        try:
            claims = jwt.decode(credentials.credentials, certs=PUBLIC_KEY, audience=AUDIENCE)
            return ACCOUNTS[claims["sub"]][1]
        except (exceptions.GoogleAuthError, ValueError, KeyError, TypeError):
            pass
    raise HTTPException(401, "Connexion requise", headers={"WWW-Authenticate": "Bearer"})
