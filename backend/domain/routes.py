from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction

from . import catalog, experiments, exposures, offline, suites
from .contracts import (
    Conversion, EvalInput, Experiment, Exposure, Judgment, Launch, OfflineResult, Page, Profile,
    ResultClick, Search, Suite, SuiteInput, Visitor,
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
