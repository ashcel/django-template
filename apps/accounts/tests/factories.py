from typing import TYPE_CHECKING, Any

import factory
from django.utils import timezone

from apps.accounts.models import User

TEST_PASSWORD = "Purple!Falcon42Nest"  # long/uncommon enough to clear AUTH_PASSWORD_VALIDATORS


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    display_name = "Test User"
    email_verified_at = factory.LazyFunction(timezone.now)

    if TYPE_CHECKING:
        # factory_boy ships no stubs; tell mypy that calling the factory returns a User.
        def __new__(cls, **kwargs: Any) -> User:  # type: ignore[misc]
            ...

    @classmethod
    def _create(cls, model_class: type[User], *args: Any, **kwargs: Any) -> User:
        password = kwargs.pop("password", TEST_PASSWORD)
        return model_class.objects.create_user(password=password, **kwargs)
