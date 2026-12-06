from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class SuiteState(StrEnum):
    EDITING = "editing"
    FROZEN = "frozen"


class ExperimentState(StrEnum):
    RUNNING = "running"
    CLOSED = "closed"


Arm = Literal["baseline", "candidate"]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,47}$")]
Visitor = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{3,79}$")]
RowId = Annotated[int, Field(ge=1, le=9_223_372_036_854_775_807)]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Profile(Input):
    code: Code
    title_weight: int = Field(ge=0, le=10)
    summary_weight: int = Field(ge=0, le=10)

    @model_validator(mode="after")
    def positive_total(self):
        if self.title_weight + self.summary_weight == 0:
            raise ValueError("检索权重之和需大于零")
        return self


class Page(Input):
    slug: Code
    title: str = Field(min_length=1, max_length=140)
    summary: str = Field(min_length=1, max_length=1500)
    destination: str = Field(pattern=r"^/[a-zA-Z0-9][A-Za-z0-9/_-]{0,139}$")


class SuiteInput(Input):
    code: Code
    title: str = Field(min_length=1, max_length=100)


class Suite(SuiteInput):
    status: SuiteState
    corpus_size: int
    query_count: int


class Judgment(Input):
    query: str = Field(min_length=2, max_length=100)
    page_slug: Code
    relevance: int = Field(ge=0, le=3)


class EvalInput(Input):
    suite_code: Code
    baseline: Code
    candidate: Code
    depth: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def two_profiles(self):
        if self.baseline == self.candidate:
            raise ValueError("需要两个不同的检索配置")
        return self


class Evaluation(EvalInput):
    id: RowId
    job_id: RowId | None
    status: Literal["queued", "scored"]


class QueryScore(BaseModel):
    query: str
    arm: Arm
    ranking: list[str]
    ndcg: float


class OfflineResult(Evaluation):
    means: dict[Arm, float]
    per_query: list[QueryScore]


class Launch(Input):
    evaluation_id: RowId
    label: str = Field(min_length=1, max_length=80)
    min_per_arm: int = Field(ge=3, le=10_000)


class Experiment(Launch):
    id: RowId
    status: ExperimentState
    conclusion: Literal["baseline", "candidate", "inconclusive"] | None


class Search(Input):
    visitor: Visitor
    query: str = Field(min_length=2, max_length=100)


class Exposure(BaseModel):
    id: RowId
    experiment_id: RowId
    visitor: Visitor
    arm: Arm
    query: str
    ranking: list[str]
    happened_at: AwareDatetime


class ResultClick(Input):
    exposure_id: RowId
    page_slug: Code


class Conversion(ResultClick):
    happened_at: AwareDatetime
