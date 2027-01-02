import unittest
import uuid
from unittest.mock import patch

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from src.app import AppFactory
from src.config import get_settings
from src.utils.db_manager import get_db_session
from src.utils.jwt_codec import JWTSignerVerifier


class AuthenticationFunctionalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        settings = get_settings()
        engine = create_async_engine(settings.database_url)
        self.addAsyncCleanup(engine.dispose)
        connection = await engine.connect()
        self.addAsyncCleanup(connection.close)
        transaction = await connection.begin()
        self.addAsyncCleanup(transaction.rollback)

        async def test_db_session():
            async with AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as session:
                try:
                    yield session
                    await session.commit()
                finally:
                    await session.rollback()

        private_key = ec.generate_private_key(ec.SECP256R1())
        private_pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()
        public_pem = (
            private_key.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode()
        )
        signer = JWTSignerVerifier(
            private_key=private_pem,
            public_key=public_pem,
            key_id="functional-test",
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            leeway_seconds=settings.jwt_leeway_seconds,
        )
        signer_patch = patch(
            "src.services.token.get_jwt_signer_verifier", return_value=signer
        )
        signer_patch.start()
        self.addCleanup(signer_patch.stop)

        app = AppFactory().create()
        app.dependency_overrides[get_db_session] = test_db_session
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        )
        self.addAsyncCleanup(self.client.aclose)

    def assert_status(self, response: httpx.Response, expected: int) -> None:
        detail = response.text if response.is_error else "<non-error response omitted>"
        self.assertEqual(
            response.status_code,
            expected,
            f"{response.request.method} {response.request.url.path}: "
            f"HTTP {response.status_code}; API response: {detail}",
        )

    @staticmethod
    def build_user() -> dict[str, str]:
        identifier = uuid.uuid4()
        return {
            "email": f"functional-{identifier.hex}@example.com",
            "phone_number": f"+1{identifier.int % 10**12:012d}",
            "password_hash": "FunctionalTest123",
            "full_name": "Functional Test",
        }

    async def test_register_user(self) -> None:
        user = self.build_user()
        response = await self.client.post("/api/v1/user", json=user)

        self.assert_status(response, 201)
        registered = response.json()
        self.assertEqual(registered["email"], user["email"])
        self.assertEqual(registered["phone_number"], user["phone_number"])
        self.assertEqual(registered["full_name"], user["full_name"])
        self.assertEqual(registered["role"], "USER")
        self.assertTrue(registered["id"])
        self.assertNotIn("password_hash", registered)

    async def test_register_then_login(self) -> None:
        user = self.build_user()
        registration = await self.client.post("/api/v1/user", json=user)
        self.assert_status(registration, 201)

        response = await self.client.post(
            "/api/v1/auth/login",
            json={"email": user["email"], "password_hash": user["password_hash"]},
        )

        self.assert_status(response, 200)
        tokens = response.json()
        self.assertTrue(tokens["access_token"])
        self.assertTrue(tokens["refresh_token"])
        self.assertEqual(tokens["token_type"].lower(), "bearer")
        self.assertGreater(tokens["expires_in"], 0)
        self.assertGreater(tokens["refresh_expires_in"], 0)
