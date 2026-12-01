from django import forms


def verify_relation_ownership(qs, actor):
    return bool(qs.filter(actor=actor))


class BaseModelForm(forms.ModelForm):
    """ModelForm that knows about ``actor`` ownership and partial updates.

    Extra ``Meta`` options:

        required     — fields the form forces even if the model allows blank
        ownership    — FK fields whose target must belong to ``actor``
        hide         — fields rendered with their hidden widget
        parent_field — field rendered read-only (a fixed parent relation)

    With ``update=True`` only the submitted fields are validated/saved, which is
    what PATCH-style requests need.
    """

    def __init__(self, actor=None, update=False, **kwargs):
        super().__init__(**kwargs)

        # Related fields are addressed by uid in the API, not by pk.
        if self.instance:
            for name, field in self.fields.items():
                if (
                    isinstance(field, forms.ModelChoiceField)
                    and field.to_field_name
                    and name in self.initial
                    and self.initial[name]
                ):
                    self.initial[name] = getattr(getattr(self.instance, name), field.to_field_name)

        if hasattr(self.data, "_mutable"):
            self.data._mutable = True

        self.data["actor"] = actor.id if actor else None

        self.changed_data = list(self.data.keys())

        if update:
            update_fields = self.fields.copy()
            for key in self.fields:
                if key not in self.changed_data:
                    del update_fields[key]

            if len(update_fields) > 0:
                self.fields = update_fields
            else:
                self.errors.clear()
                self.add_error(field=None, error="There's no valid fields. Please check your input.")

        if hasattr(self.Meta, "required"):
            for item in self.Meta.required:
                if item not in self.changed_data and not update:
                    self.add_error(field=item, error="This field is required.")

        if hasattr(self.Meta, "ownership"):
            for item in self.Meta.ownership:
                if item in self.changed_data and not verify_relation_ownership(
                    self.fields[item].queryset, self.data["actor"]
                ):
                    self.add_error(
                        field=item,
                        error="This item does not exist or belongs to a different user.",
                    )

        self.disable_actor_field()

        if hasattr(self.Meta, "hide"):
            for item in self.Meta.hide:
                self.fields[item].widget = self.fields[item].hidden_widget()

        if hasattr(self.Meta, "parent_field"):
            widget = self.fields[self.Meta.parent_field].widget
            widget.attrs["readonly"] = True
            widget.attrs["style"] = "pointer-events:none"
            widget.attrs["tabindex"] = "-1"

    def disable_actor_field(self):
        if "actor" in self.fields:
            self.fields["actor"].widget = self.fields["actor"].hidden_widget()
