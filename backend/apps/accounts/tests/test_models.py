import pytest
from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction

from apps.accounts.models import User
from conftest import PASSWORD


@pytest.mark.django_db
class TestUserModel:
    def test_create_user_stores_lowercase_email(self):
        user = User.objects.create_user("  Jane.Doe@Example.COM ", PASSWORD)
        assert user.email == "jane.doe@example.com"
        assert str(user) == "jane.doe@example.com"
        assert user.check_password(PASSWORD)
        assert not user.is_staff
        assert not user.is_superuser

    def test_user_has_no_username(self):
        assert not hasattr(User, "username") or User.username is None
        assert User.USERNAME_FIELD == "email"

    def test_email_is_required(self):
        with pytest.raises(ValueError):
            User.objects.create_user("", PASSWORD)

    def test_email_unique_regardless_of_case(self):
        User.objects.create_user("jane@example.com", PASSWORD)
        with pytest.raises(IntegrityError), transaction.atomic():
            User.objects.create_user("JANE@example.com", PASSWORD)

    def test_database_rejects_uppercase_email_written_directly(self):
        user = User.objects.create_user("jane@example.com", PASSWORD)
        with pytest.raises(IntegrityError), transaction.atomic(), connection.cursor() as cur:
            cur.execute(
                f"UPDATE {User._meta.db_table} SET email = %s WHERE id = %s",
                ["JANE@example.com", user.pk],
            )

    def test_update_via_queryset_cannot_bypass_lowercase(self):
        user = User.objects.create_user("jane@example.com", PASSWORD)
        with pytest.raises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(email="Jane@example.com")

    def test_sign_in_with_any_capitalization(self):
        User.objects.create_user("jane@example.com", PASSWORD)
        assert authenticate(username="JANE@Example.com", password=PASSWORD) is not None

    def test_create_superuser(self):
        admin = User.objects.create_superuser("root@example.com", PASSWORD)
        assert admin.is_staff and admin.is_superuser

    def test_create_superuser_requires_flags(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser("root@example.com", PASSWORD, is_superuser=False)

    @pytest.mark.parametrize("phone", ["+1 555 123 4567", "(555) 123-4567", "07700900123"])
    def test_valid_phone_numbers(self, phone):
        user = User(email="a@example.com", phone=phone)
        user.full_clean(exclude=["password"])

    @pytest.mark.parametrize("phone", ["abc", "12", "+1 555 CALL NOW", "1234567890123456", "---()"])
    def test_invalid_phone_numbers(self, phone):
        user = User(email="a@example.com", phone=phone)
        with pytest.raises(ValidationError) as exc:
            user.full_clean(exclude=["password"])
        assert "phone" in exc.value.message_dict

    def test_many_users_without_stripe_customer(self):
        User.objects.create_user("a@example.com", PASSWORD)
        User.objects.create_user("b@example.com", PASSWORD)
        assert User.objects.filter(stripe_customer_id="").count() == 2

    def test_stripe_customer_id_unique_when_set(self):
        User.objects.create_user("a@example.com", PASSWORD, stripe_customer_id="cus_123")
        with pytest.raises(IntegrityError), transaction.atomic():
            User.objects.create_user("b@example.com", PASSWORD, stripe_customer_id="cus_123")
