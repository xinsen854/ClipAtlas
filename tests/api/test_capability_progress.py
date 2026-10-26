from types import SimpleNamespace
from unittest.mock import patch

from clipatlas.api.routes.library import _estimate
from tests.api.test_library_live_progress import setup


def test_fourteen_layers_use_real_checkpoints_and_do_not_invent_annotations(tmp_path):
    client, _, _, item, _, _, _ = setup(tmp_path)
    layers = client.get(f'/api/v1/library/items/{item.id}').json()['layers']
    assert len(layers) == 14
    assert layers[0]['status'] == 'completed'
    assert layers[3]['completed'] == 0
    assert layers[9]['status'] == 'processing'


def test_eta_needs_samples_and_does_not_count_down_past_zero():
    item = SimpleNamespace(id='one', size_bytes=100)
    worker = SimpleNamespace(processing_samples=[], processing_started={})
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(library_worker=worker)))
    assert _estimate(request, [item]) == (None, 0)
    worker.processing_samples = [(200, 20)]
    assert _estimate(request, [item]) == (10, 1)
    worker.processing_started = {'one': 0}
    with patch('clipatlas.api.routes.library.time.monotonic', return_value=11):
        assert _estimate(request, [item]) == (None, 1)
