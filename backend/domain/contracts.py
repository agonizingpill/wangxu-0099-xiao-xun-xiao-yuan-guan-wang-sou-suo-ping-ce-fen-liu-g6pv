from enum import StrEnum
from typing import Annotated, Literal

from pydantic import AliasChoices, AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class SuiteState(StrEnum):
    EDITING = "editing"
    FROZEN = "frozen"


class ExperimentState(StrEnum):
    RUNNING = "running"
    CLOSED = "closed"


class BundleState(StrEnum):
    INSTALLING = "installing"
    READY = "ready"
    RETIRED = "retired"


Arm = Literal["baseline", "candidate"]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,47}$")]
Visitor = Annotated[str, Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{3,79}$")]
RowId = Annotated[int, Field(ge=1, le=9_223_372_036_854_775_807)]


class Input(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True, extra="forbid", populate_by_name=True,
    )


class Profile(Input):
    code: Code
    title_weight: int = Field(ge=0, le=10)
    summary_weight: int = Field(ge=0, le=10)

    @model_validator(mode="after")
    def positive_total(self):
        if self.title_weight + self.summary_weight == 0:
            raise ValueError("检索权重之和需大于零")
        return self


SizeBytes = Annotated[
    int, Field(ge=0, le=10_000_000_000_000, validation_alias=AliasChoices("size_bytes", "size", "bytes")),
]
CapacityBytes = Annotated[
    int, Field(ge=0, le=10_000_000_000_000,
               validation_alias=AliasChoices("capacity_bytes", "capacity", "limit_bytes")),
]


class Page(Input):
    slug: Code
    title: str = Field(min_length=1, max_length=140)
    summary: str = Field(min_length=1, max_length=1500)
    destination: str = Field(pattern=r"^/[a-zA-Z0-9][A-Za-z0-9/_-]{0,139}$")
    size_bytes: SizeBytes = 0


class PageSize(Input):
    size_bytes: SizeBytes


class InquiryCount(Input):
    inquiry_count: Annotated[
        int,
        Field(ge=0, le=9_223_372_036_854_775_807,
              validation_alias=AliasChoices("inquiry_count", "inquiries", "consultations", "visits")),
    ]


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
    inquiry_count: Annotated[
        int | None,
        Field(default=None, ge=0, le=9_223_372_036_854_775_807,
              validation_alias=AliasChoices("inquiry_count", "inquiries", "consultations", "visits")),
    ]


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


class BundleLaunch(Input):
    profile: Code
    capacity_bytes: CapacityBytes


class OfflineBundleLaunch(BundleLaunch):
    suite_code: Code


class OfflineSearchQuery(Input):
    suite_code: Code
    query: str = Field(min_length=2, max_length=100)
    limit: int | None = Field(default=None, ge=1, le=200)


class BundleInstall(Input):
    page_slugs: Annotated[
        list[Code] | None,
        Field(default=None, max_length=1000,
              validation_alias=AliasChoices("page_slugs", "pages", "slugs")),
    ]
    limit: Annotated[
        int | None,
        Field(default=None, ge=1, le=1000,
              validation_alias=AliasChoices("limit", "max_pages", "batch")),
    ]


class BundleSearchQuery(Input):
    query: str = Field(min_length=2, max_length=100)
    limit: int | None = Field(default=None, ge=1, le=200)


class BundlePage(BaseModel):
    page_slug: Code
    size_bytes: int
    title: str
    summary: str
    destination: str
    position: int
    installed_at: AwareDatetime | None


class Bundle(BaseModel):
    id: RowId
    suite_code: Code
    profile: Code
    capacity_bytes: int
    version: int
    status: BundleState
    total_bytes: int
    query_count: int
    covered_queries: int
    top1_queries: int
    covered_inquiries: int
    top1_inquiries: int
    pages: list[BundlePage]
    created_at: AwareDatetime
    activated_at: AwareDatetime | None
    retired_at: AwareDatetime | None


class BundleHit(BaseModel):
    page_slug: Code
    title: str
    destination: str
    size_bytes: int


class BundleSearchResult(BaseModel):
    bundle_id: RowId
    version: int
    bundle_version: int
    bundle_status: BundleState
    query: str
    hits: list[str]
    hit_pages: list[str]
    top_hit: str | None
    pages: list[BundleHit]


class PlanPage(BaseModel):
    page_slug: Code
    size_bytes: int
    position: int


class Plan(BaseModel):
    suite_code: Code
    profile: Code
    capacity_bytes: int
    used_bytes: int
    query_count: int
    covered_queries: int
    top1_queries: int
    covered_inquiries: int
    top1_inquiries: int
    pages: list[PlanPage]
