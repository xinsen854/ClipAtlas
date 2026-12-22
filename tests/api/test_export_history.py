from types import SimpleNamespace
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from clipatlas.api.routes.exports import _resolve_export_options, ExportJianyingRequest
from clipatlas.speech.batches import BatchEntry, NarrationBatch
from clipatlas.speech.store import NarrationStore


def test_old_portrait_batch(tmp_path):
    store = NarrationStore(tmp_path/'batch.db')
    pid, plan = uuid4(), uuid4()
    now = datetime.now(timezone.utc)
    for i in range(101):
        entry = BatchEntry(id='a', title='sample', text='首句。', audio_name='a.wav',
                           audio_size=1, plan_id=uuid4() if i else plan)
        store.save_batch(NarrationBatch(project_id=pid, name=str(i), export_ratio='9:16',
                         entries=[entry], created_at=now + timedelta(seconds=i)))
    state = SimpleNamespace(narration_store=store, rough_cut_store=SimpleNamespace(
        get_plan=lambda _: SimpleNamespace(project_id=pid)))
    result = _resolve_export_options(SimpleNamespace(app=SimpleNamespace(state=state)), plan,
                                     ExportJianyingRequest(plan_id=plan))
    assert result[:3] == ('首句', 1080, 1920)
