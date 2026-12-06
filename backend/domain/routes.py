from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction

from . import bundles, catalog, experiments, exposures, offline, suites
from .contracts import (
    Bundle, BundleInstall, BundleLaunch, BundleSearchQuery, BundleSearchResult, Conversion, EvalInput,
    Experiment, Exposure, InquiryCount, Judgment, Launch, OfflineBundleLaunch, OfflineResult,
    OfflineSearchQuery, Page, PageSize, Plan, Profile, ResultClick, Search, Suite, SuiteInput, Visitor,
)

router = APIRouter(prefix="/campus-search", tags=["Campus search"])
reader, editor, lead = allow(), allow("operator", "admin"), allow("admin")


@router.get("/profiles", response_model=list[Profile])
def profiles(_user=Depends(reader)):
    with transaction() as conn:
        return catalog.profiles(conn)


@router.post("/profiles", status_code=201, response_model=Profile)
def register_profile(change: Profile, _user=Depends(editor)):
    with transaction() as conn:
        return catalog.register_profile(conn, change)


@router.get("/pages", response_model=list[Page])
def pages(_user=Depends(reader)):
    with transaction() as conn:
        return catalog.pages(conn)


@router.get("/pages/{slug}", response_model=Page)
def page(slug: str, _user=Depends(reader)):
    with transaction() as conn:
        return catalog.get_page(conn, slug)


@router.post("/pages", status_code=201, response_model=Page)
def register_page(change: Page, _user=Depends(editor)):
    with transaction() as conn:
        return catalog.register_page(conn, change)


@router.patch("/pages/{slug}", response_model=Page)
def resize_page(slug: str, change: PageSize, _user=Depends(editor)):
    with transaction() as conn:
        return catalog.resize_page(conn, slug, change.size_bytes)


@router.get("/suites", response_model=list[Suite])
def judgment_suites(_user=Depends(reader)):
    with transaction() as conn:
        return suites.list_suites(conn)


@router.post("/suites", status_code=201, response_model=Suite)
def new_suite(change: SuiteInput, _user=Depends(editor)):
    with transaction() as conn:
        return suites.register(conn, change)


@router.get("/suites/{code}/judgments", response_model=list[Judgment])
def judgments(code: str, _user=Depends(reader)):
    with transaction() as conn:
        return suites.judgments(conn, code)


@router.post("/suites/{code}/judgments", response_model=Judgment)
def judge(code: str, change: Judgment, _user=Depends(editor)):
    with transaction() as conn:
        return suites.judge(conn, code, change)


@router.post("/suites/{code}/queries/{query}/inquiries", response_model=Suite)
def set_inquiries(code: str, query: str, change: InquiryCount, _user=Depends(editor)):
    with transaction() as conn:
        return suites.set_inquiries(conn, code, query, change.inquiry_count)


@router.post("/suites/{code}/freeze", response_model=Suite)
def freeze(code: str, _user=Depends(editor)):
    with transaction() as conn:
        return suites.freeze(conn, code)


@router.post("/evaluations", status_code=202)
def queue(change: EvalInput, _user=Depends(editor)):
    with transaction() as conn:
        return offline.queue(conn, change)


@router.get("/evaluations/{row_id}", response_model=OfflineResult)
def evaluation(row_id: int, _user=Depends(reader)):
    with transaction() as conn:
        return offline.results(conn, row_id)


@router.get("/bundles", response_model=list[Bundle])
def all_bundles(_user=Depends(reader)):
    with transaction() as conn:
        return bundles.every(conn)


@router.get("/suites/{code}/plan", response_model=Plan)
def bundle_plan(
    code: str, profile: str = "title-first", capacity_bytes: int = Query(ge=0),
    _user=Depends(reader),
):
    with transaction() as conn:
        return bundles.plan(conn, code, profile, capacity_bytes)


@router.get("/suites/{code}/bundles", response_model=list[Bundle])
def bundle_list(code: str, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.listing(conn, code)


@router.get("/suites/{code}/bundle", response_model=Bundle)
def active_bundle(code: str, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.active(conn, code)


@router.post("/suites/{code}/bundles", status_code=201, response_model=Bundle)
def create_bundle(code: str, change: BundleLaunch, _user=Depends(editor)):
    with transaction() as conn:
        return bundles.create(conn, code, change)


@router.get("/bundles/{bundle_id}", response_model=Bundle)
def bundle(bundle_id: int, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.detail(conn, bundle_id)


@router.post("/bundles/{bundle_id}/install", response_model=Bundle)
def install(bundle_id: int, change: BundleInstall | None = None, _user=Depends(editor)):
    with transaction() as conn:
        return bundles.install(conn, bundle_id, change or BundleInstall())


@router.get("/suites/{code}/search", response_model=BundleSearchResult)
def offline_search(code: str, query: str = Query(min_length=2, max_length=100),
                   limit: int = Query(20, ge=1, le=200), _user=Depends(reader)):
    with transaction() as conn:
        return bundles.search(conn, code, query, limit)


@router.post("/suites/{code}/search", response_model=BundleSearchResult)
def offline_search_body(code: str, change: BundleSearchQuery, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.search(conn, code, change.query, change.limit or 20)


@router.get("/bundles/{bundle_id}/search", response_model=BundleSearchResult)
def bundle_search(bundle_id: int, query: str = Query(min_length=2, max_length=100),
                  limit: int = Query(20, ge=1, le=200), _user=Depends(reader)):
    with transaction() as conn:
        return bundles.search_bundle(conn, bundle_id, query, limit)


@router.post("/bundles/{bundle_id}/search", response_model=BundleSearchResult)
def bundle_search_body(bundle_id: int, change: BundleSearchQuery, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.search_bundle(conn, bundle_id, change.query, change.limit or 20)


# 兼容以「offline-*」命名的调用方。
@router.get("/offline-bundles", response_model=list[Bundle])
def offline_bundles(_user=Depends(reader)):
    with transaction() as conn:
        return bundles.every(conn)


@router.post("/offline-bundles", status_code=201, response_model=Bundle)
def offline_bundle_create(change: OfflineBundleLaunch, _user=Depends(editor)):
    with transaction() as conn:
        return bundles.create(conn, change.suite_code, change)


@router.get("/offline-bundles/{bundle_id}", response_model=Bundle)
def offline_bundle_detail(bundle_id: int, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.detail(conn, bundle_id)


@router.post("/offline-bundles/{bundle_id}/install", response_model=Bundle)
def offline_bundle_install(
    bundle_id: int, change: BundleInstall | None = None, _user=Depends(editor)
):
    with transaction() as conn:
        return bundles.install(conn, bundle_id, change or BundleInstall())


@router.get("/offline-bundles/{bundle_id}/search", response_model=BundleSearchResult)
def offline_bundle_search(
    bundle_id: int, query: str = Query(min_length=2, max_length=100),
    limit: int = Query(20, ge=1, le=200), _user=Depends(reader),
):
    with transaction() as conn:
        return bundles.search_bundle(conn, bundle_id, query, limit)


@router.get("/offline-search", response_model=BundleSearchResult)
def offline_search_root(
    suite_code: str = Query(min_length=2, max_length=48),
    query: str = Query(min_length=2, max_length=100),
    limit: int = Query(20, ge=1, le=200), _user=Depends(reader),
):
    with transaction() as conn:
        return bundles.search(conn, suite_code, query, limit)


@router.post("/offline-search", response_model=BundleSearchResult)
def offline_search_root_body(change: OfflineSearchQuery, _user=Depends(reader)):
    with transaction() as conn:
        return bundles.search(conn, change.suite_code, change.query, change.limit or 20)


@router.get("/experiments", response_model=list[Experiment])
def running_experiments(_user=Depends(reader)):
    with transaction() as conn:
        return experiments.list_experiments(conn)


@router.post("/experiments", status_code=201, response_model=Experiment)
def launch(change: Launch, _user=Depends(lead)):
    with transaction() as conn:
        return experiments.launch(conn, change)


@router.get("/experiments/{experiment_id}")
def experiment(experiment_id: int, _user=Depends(reader)):
    with transaction() as conn:
        return experiments.detail(conn, experiment_id)


@router.get("/experiments/{experiment_id}/assignments/{visitor}")
def assignment(experiment_id: int, visitor: Visitor, _user=Depends(reader)):
    with transaction() as conn:
        return exposures.assignment(conn, experiment_id, visitor)


@router.post("/experiments/{experiment_id}/search", response_model=Exposure)
def serve(experiment_id: int, change: Search, _user=Depends(editor)):
    with transaction() as conn:
        return exposures.serve(conn, experiment_id, change)


@router.post("/experiments/{experiment_id}/click", response_model=Conversion)
def convert(experiment_id: int, change: ResultClick, _user=Depends(editor)):
    with transaction() as conn:
        return exposures.convert(conn, experiment_id, change)


@router.post("/experiments/{experiment_id}/close", response_model=Experiment)
def close(experiment_id: int, _user=Depends(lead)):
    with transaction() as conn:
        return experiments.close(conn, experiment_id)
