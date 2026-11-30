"""Print an ES256 key pair as JWT_PRIVATE_KEY and JWT_PUBLIC_KEY environment lines."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec


def to_env_value(pem: bytes) -> str:
    """Return a PEM as a single-line value with escaped newlines."""
    return pem.decode("utf-8").strip().replace("\n", "\\n")


def main() -> None:
    """Generate a P-256 key pair and print it in .env format."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    print(f'JWT_PRIVATE_KEY="{to_env_value(private_pem)}"')
    print(f'JWT_PUBLIC_KEY="{to_env_value(public_pem)}"')


if __name__ == "__main__":
    main()
