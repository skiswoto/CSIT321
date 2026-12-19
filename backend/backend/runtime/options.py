"""Bounded, recorded trial design. Uploads cannot supply shell commands."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RuntimeOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    enabled: bool = True
    trials_per_condition: int = Field(default=100, ge=10, le=150)
    warmup_trials: int = Field(default=10, ge=2, le=20)
    sessions: int = Field(default=2, ge=1, le=2)
    include_error: bool = False
    prompt_activity: str = Field(
        default="", max_length=200, pattern=r"^[A-Za-z0-9_.$]*$"
    )
    prompt_button: str = Field(default="", max_length=100)
    decision_class: str = Field(
        default="", max_length=200, pattern=r"^[A-Za-z0-9_.$]*$"
    )
    decision_method: str = Field(
        default="", max_length=100, pattern=r"^[A-Za-z0-9_$]*$"
    )

    @model_validator(mode="after")
    def paired_endpoint(self):
        if bool(self.decision_class) != bool(self.decision_method):
            raise ValueError(
                "Provide both the decision class and method, or leave both empty."
            )
        return self
