from typing import TYPE_CHECKING, Any

import factory

from apps.accounts.tests.factories import UserFactory
from apps.notes.models import Note


class NoteFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Note

    title = factory.Sequence(lambda n: f"Note {n}")
    body = "Body"
    owner = factory.SubFactory(UserFactory)

    if TYPE_CHECKING:
        # factory_boy ships no stubs; tell mypy that calling the factory returns a Note.
        def __new__(cls, **kwargs: Any) -> Note:  # type: ignore[misc]
            ...
