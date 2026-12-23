import pytest
from exam import data

needs_record = pytest.mark.skipif(data.data_dir() is None, reason="EXAM_DATA is not set")
