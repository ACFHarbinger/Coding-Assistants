import pytest
from control.src.graph.graph import ResearchGraph
from control.src.graph.schema import Provenance


@pytest.fixture
def graph() -> ResearchGraph:
    return ResearchGraph(":memory:")


@pytest.fixture
def prov() -> Provenance:
    return Provenance(added_by="tester", source="test://fixture")
