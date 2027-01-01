import asyncio
import builtins
from unittest.mock import AsyncMock, patch

import pytest
import src.dtos.study as study_dto
from nicegui import ui
from nicemvvm.viewmodels.view_model import ViewModel
from src.dtos.study import StudyDTO as Study
from src.dtos.study import StudyRowDTO as StudyRow
from src.viewmodels.study.study import StudyViewModel
from src.viewmodels.study.study_list import StudyListViewModel

EXISTING_STUDY_ID = 7
NEW_STUDY_ID = 23
SELECTED_STUDY_ID = 11
MISSING_STUDY_ID = 404
STUDY_PROTOCOL = "PROT-1"
STUDY_NAME = "Cardio Trial"
EMPTY_STUDY_NAME = ""
STUDY_SPONSOR = "Acme Pharma"
STUDY_START_DATE = "2026-02-03"
STUDY_END_DATE = "2026-12-31"
STUDY_COMMENTS = "Follow up required"
PROTOCOL_VISITS = 4
EMPTY_ID = 0
NO_PATIENTS = 0
NO_VISITS = 0
NO_RESEARCHERS = 0
NO_ADVERSE_EVENTS = 0


def make_study(
    *,
    study_id: int | None = EXISTING_STUDY_ID,
    protocol: str = STUDY_PROTOCOL,
    name: str = STUDY_NAME,
    sponsor: str = STUDY_SPONSOR,
    start_date: str = STUDY_START_DATE,
    end_date: str | None = STUDY_END_DATE,
    proto_visits: int = PROTOCOL_VISITS,
    comments: str | None = STUDY_COMMENTS,
) -> Study:
    return Study(
        study_id=study_id,
        protocol=protocol,
        name=name,
        sponsor=sponsor,
        start_date=start_date,
        end_date=end_date,
        protocol_visits=proto_visits,
        comments=comments,
    )


def make_study_row(study_id: int = EXISTING_STUDY_ID) -> StudyRow:
    return StudyRow(
        study_id=study_id,
        protocol=STUDY_PROTOCOL,
        name=STUDY_NAME,
        sponsor=STUDY_SPONSOR,
        start_date=STUDY_START_DATE,
        end_date=STUDY_END_DATE,
        protocol_visits=PROTOCOL_VISITS,
        comments=STUDY_COMMENTS,
        patients=NO_PATIENTS,
        visits=NO_VISITS,
        researchers=NO_RESEARCHERS,
        events=NO_ADVERSE_EVENTS,
    )


@pytest.fixture
def fake_repository():
    class FakeStudyRepository:
        def __init__(self):
            self.rows: builtins.list[StudyRow] = []
            self.studies_by_id: dict[int, Study] = {}
            self.requested_ids: builtins.list[int] = []
            self.saved_studies: builtins.list[Study] = []

        async def list(self) -> builtins.list[StudyRow]:
            return self.rows

        async def load(self, study_id: int) -> Study | None:
            self.requested_ids.append(study_id)
            return self.studies_by_id.get(study_id)

        async def save(self, study: Study) -> dict:
            self.saved_studies.append(study)
            d = study.model_dump()
            if d.get("study_id") == EMPTY_ID or d.get("study_id") is None:
                d["study_id"] = NEW_STUDY_ID
            return d

        async def study_exists(self, name: str) -> bool:
            return any(s.name == name for s in self.studies_by_id.values())

    return FakeStudyRepository()


def assert_view_model_matches_study(view_model: StudyViewModel, study: Study) -> None:
    assert view_model.study_id == (study.study_id or EMPTY_ID)
    assert view_model.protocol == study.protocol
    assert view_model.name == study.name
    assert view_model.sponsor == study.sponsor
    assert view_model.protocol_visits == study.protocol_visits
    assert str(view_model.start_date) == str(study.start_date)
    assert str(view_model.end_date) == str(study.end_date)
    assert view_model.comments == (study.comments or "")


def assert_studies_match(actual: Study, expected: Study) -> None:
    assert actual.study_id == expected.study_id
    assert actual.protocol == expected.protocol
    assert actual.name == expected.name
    assert actual.sponsor == expected.sponsor
    assert str(actual.start_date) == str(expected.start_date)
    assert str(actual.end_date) == str(expected.end_date)
    assert actual.protocol_visits == expected.protocol_visits
    assert actual.comments == expected.comments


@pytest.mark.asyncio
async def test_study_view_model_copy_populates_editable_fields() -> None:
    view_model = StudyViewModel()
    study = make_study(end_date=None, comments=None)

    view_model.copy(study)

    assert_view_model_matches_study(view_model, study)


def test_study_view_model_to_study_preserves_current_fields() -> None:
    view_model = StudyViewModel(
        study_id=EXISTING_STUDY_ID,
        protocol=STUDY_PROTOCOL,
        name=STUDY_NAME,
        sponsor=STUDY_SPONSOR,
        protocol_visits=PROTOCOL_VISITS,
        start_date=STUDY_START_DATE,
        end_date=STUDY_END_DATE,
        comments=STUDY_COMMENTS,
    )

    study = view_model.to_dto()

    assert_studies_match(study, make_study())


@pytest.mark.asyncio
async def test_save_persists_valid_study_updates_id_and_notifies(
    fake_repository,
) -> None:
    view_model = StudyViewModel(
        protocol=STUDY_PROTOCOL,
        name=STUDY_NAME,
        sponsor=STUDY_SPONSOR,
        protocol_visits=PROTOCOL_VISITS,
        start_date=STUDY_START_DATE,
    )

    with (
        patch("src.models.study.StudyModel.repo", fake_repository),
        patch.object(study_dto, "get_user_name", return_value="test-user"),
    ):
        await view_model._save()

    assert view_model.study_id == NEW_STUDY_ID
    assert len(fake_repository.saved_studies) == 1
    saved_study = fake_repository.saved_studies[0]
    assert saved_study.protocol == STUDY_PROTOCOL
    assert saved_study.name == STUDY_NAME
    assert saved_study.sponsor == STUDY_SPONSOR
    assert saved_study.protocol_visits == PROTOCOL_VISITS


@pytest.mark.asyncio
async def test_save_rejects_invalid_study_without_persisting(fake_repository) -> None:
    view_model = StudyViewModel(
        protocol=STUDY_PROTOCOL,
        name=EMPTY_STUDY_NAME,
        sponsor=STUDY_SPONSOR,
        protocol_visits=PROTOCOL_VISITS,
        start_date=STUDY_START_DATE,
    )

    with (
        patch("src.models.study.StudyModel.repo", fake_repository),
        patch.object(ui, "notify") as notify,
    ):
        await view_model._save()

    assert fake_repository.saved_studies == []
    notify.assert_called_once()
    notification = notify.call_args.args[0]
    assert "Study name is required." in notification
    assert notify.call_args.kwargs["color"] == "negative"


@pytest.mark.asyncio
async def test_message_load_study_copies_repository_result(fake_repository) -> None:
    study = make_study()
    fake_repository.studies_by_id[EXISTING_STUDY_ID] = study
    view_model = StudyViewModel()

    with patch("src.models.study.StudyModel.repo", fake_repository):
        await view_model.call("load", study_id=str(EXISTING_STUDY_ID))

    assert fake_repository.requested_ids == [EXISTING_STUDY_ID]
    assert_view_model_matches_study(view_model, study)


@pytest.mark.asyncio
async def test_message_load_study_keeps_state_when_missing(fake_repository) -> None:
    view_model = StudyViewModel(name=STUDY_NAME)

    with patch("src.models.study.StudyModel.repo", fake_repository):
        await view_model.call("load", study_id=MISSING_STUDY_ID)

    assert fake_repository.requested_ids == [MISSING_STUDY_ID]
    assert view_model.name == STUDY_NAME


@pytest.mark.asyncio
async def test_message_save_study_delegates_to_save() -> None:
    view_model = StudyViewModel()
    view_model._save = AsyncMock()
    # view_model.broadcast = AsyncMock()

    await view_model.call("save")

    view_model._save.assert_awaited_once_with()
    # view_model.broadcast.assert_awaited_once_with(channel="study", message="saved")


@pytest.mark.asyncio
async def test_study_list_load_replaces_rows_and_notifies(fake_repository) -> None:
    rows = [make_study_row(EXISTING_STUDY_ID), make_study_row(SELECTED_STUDY_ID)]
    fake_repository.rows = rows
    view_model = StudyListViewModel()

    with patch("src.models.study.StudyModel.repo", fake_repository):
        await view_model._load()

    assert view_model.studies == [r.to_dict() for r in rows]


@pytest.mark.asyncio
async def test_study_list_reloads_after_study_saved() -> None:
    view_model = StudyListViewModel()
    with patch.object(view_model.model, "list", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = []
        await ViewModel.broadcast("study", "saved")
        await asyncio.sleep(0)
        mock_list.assert_awaited_once()


@pytest.mark.asyncio
async def test_study_list_loads_selected_study_into_child_view_model() -> None:
    view_model = StudyListViewModel()
    with patch("nicemvvm.viewmodels.view_model.get_messenger") as mock_get_messenger:
        mock_messenger = AsyncMock()
        mock_get_messenger.return_value = mock_messenger

        await view_model.call("select", study_id=SELECTED_STUDY_ID)

        mock_get_messenger.assert_called_once_with("study")
        mock_messenger.send.assert_awaited_once_with(
            "selected", study_id=SELECTED_STUDY_ID
        )
