from urllib.parse import quote

import pyarrow as pa
import pyarrow.ipc as ipc

from DashAI.back.dependencies.database.models import Dataset


def test_export_works_for_a_dataset_name_outside_latin1(client, tmp_path):
    dataset_dir = tmp_path / "数据"
    (dataset_dir / "dataset").mkdir(parents=True)
    table = pa.table({"a": [1, 2]})
    with ipc.new_file(str(dataset_dir / "dataset" / "data.arrow"), table.schema) as w:
        w.write_table(table)

    session_factory = client.app.container["session_factory"]
    with session_factory() as db:
        row = Dataset(name="export-latin1", file_path=dataset_dir.as_posix())
        db.add(row)
        db.commit()
        dataset_id = row.id

    try:
        response = client.get(
            "/api/v1/dataset/export/csv", params={"source": "dataset", "id": dataset_id}
        )
    finally:
        with session_factory() as db:
            db.delete(db.get(Dataset, dataset_id))
            db.commit()

    assert response.status_code == 200
    disposition = response.headers["content-disposition"]
    assert disposition == f"attachment; filename*=utf-8''{quote('数据.csv')}"
