"""Objects tagged meta.level are hidden unless the level shows them."""
from scoreboard import visibility as V

M = {"sources": {"source.opspulse.ingest.contracts":
                 {"meta": {"level": "ch10"}, "columns": {}}},
     "nodes": {"model.opspulse.stg_contracts":
               {"config": {"meta": {"level": "ch10"}}, "columns": {}},
               "test.opspulse.unique_stg_contracts_contract_id":
               {"resource_type": "test", "columns": {},
                "depends_on": {"nodes": ["model.opspulse.stg_contracts"]}},
               "model.opspulse.stg_support_tickets":
               {"columns": {"body": {},
                            "mentions_firmware_rollback":
                            {"meta": {"level": "ch10"}}}}},
     "child_map": {"source.opspulse.ingest.contracts":
                   ["model.opspulse.stg_contracts"],
                   "model.opspulse.stg_contracts": [],
                   "model.opspulse.stg_support_tickets": []},
     "parent_map": {"model.opspulse.stg_contracts":
                    ["source.opspulse.ingest.contracts"],
                    "model.opspulse.stg_support_tickets": []}}


def test_default_hides_everything_tagged():
    assert V.hidden(M, frozenset()) == {
        "source.opspulse.ingest.contracts", "model.opspulse.stg_contracts",
        "test.opspulse.unique_stg_contracts_contract_id",
        "model.opspulse.stg_support_tickets.mentions_firmware_rollback"}


def test_show_reveals():
    assert V.hidden(M, frozenset({"ch10"})) == set()
    assert V.filtered(M, frozenset({"ch10"})) is M


def test_filtered_drops_nodes_and_edges():
    f = V.filtered(M, frozenset())
    assert "model.opspulse.stg_contracts" not in f["nodes"]
    assert f["child_map"] == {"model.opspulse.stg_support_tickets": []}
    assert "test.opspulse.unique_stg_contracts_contract_id" not in f["nodes"]
    assert "model.opspulse.stg_support_tickets" in f["nodes"]
