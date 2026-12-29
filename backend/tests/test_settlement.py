from app.settlement import ParticipantInfo, _settle_greedy, compute_settlement


def _make_people(names: list[str]) -> list[ParticipantInfo]:
    return [ParticipantInfo(id=i + 1, name=name, color="#3B6E4C") for i, name in enumerate(names)]


def _apply_transfers(balances: dict[int, int], transfers) -> dict[int, int]:
    result = dict(balances)
    for t in transfers:
        result[t.from_id] += t.amount_cents
        result[t.to_id] -= t.amount_cents
    return result


def test_user_picnic_example_seven_people():
    people = _make_people(["Juan", "Pilar", "Marta", "Carlos", "Lucía", "Diego", "Sofía"])
    # Juan paid 100€, Pilar paid 50€ -> total 150€ among 7
    result = compute_settlement(
        participants=people,
        expenses=[(1, 10000), (2, 5000)],
    )

    assert result.total_cents == 15000
    assert result.participant_count == 7
    assert result.algorithm == "exact"

    # Shares sum strictly to total, nets sum strictly to 0
    assert sum(b.share_cents for b in result.balances) == 15000
    assert sum(b.net_cents for b in result.balances) == 0

    # At most 6 transfers for 7 people (here 5 debtors -> 2 creditors = 6 moves)
    assert len(result.transfers) == 6

    # Applying transfers zeroes out every participant's balance
    after = _apply_transfers({b.participant_id: b.net_cents for b in result.balances}, result.transfers)
    assert all(val == 0 for val in after.values())


def test_exact_beats_greedy_with_zero_sum_subgroups():
    # Balances:
    # A: -10, B: -6, C: -4, D: +12, E: +8
    # Wait -> greedy takes (-10, +12) -> left: D=+2, E=+8, B=-6, C=-4 -> (-6, +8) -> E=+2, C=-4 -> (-4, +2), (-2, +2) = 4 moves
    # Exact finds {A:-10, C:-4...} or let's use classic 4-person/6-person example:
    # Balances: [-6, -5, -4, +10, +5] -> subsets {-5, +5} and {-6, -4, +10} = 3 moves instead of 4!
    people = _make_people(["A", "B", "C", "D", "E"])
    # Average share = 1000. Paid: A=400 (-600), B=500 (-500), C=600 (-400), D=2000 (+1000), E=1500 (+500)
    expenses = [(1, 400), (2, 500), (3, 600), (4, 2000), (5, 1500)]
    result = compute_settlement(people, expenses)

    entries = [(p, b.net_cents) for p, b in zip(people, result.balances, strict=True) if b.net_cents != 0]
    greedy_transfers = _settle_greedy(entries)

    assert len(greedy_transfers) == 4
    assert len(result.transfers) == 3
    assert result.algorithm == "exact"

    after = _apply_transfers({b.participant_id: b.net_cents for b in result.balances}, result.transfers)
    assert all(val == 0 for val in after.values())


def test_no_expenses_produces_no_transfers():
    people = _make_people(["Ana", "Luis", "Eva"])
    result = compute_settlement(people, [])
    assert result.total_cents == 0
    assert result.transfers == []
    assert all(b.net_cents == 0 for b in result.balances)


def test_unassigned_expense_is_tracked_separately():
    people = _make_people(["Ana", "Luis"])
    result = compute_settlement(people, [(None, 2500), (1, 1000)])
    assert result.total_cents == 1000
    assert result.unassigned_expense_cents == 2500
    assert len(result.transfers) == 1
    assert result.transfers[0].from_name == "Luis"
    assert result.transfers[0].to_name == "Ana"
    assert result.transfers[0].amount_cents == 500


def test_greedy_fallback_for_large_group():
    people = _make_people([f"P{i}" for i in range(15)])
    # Only P1 paid 150€
    result = compute_settlement(people, [(1, 15000)])
    assert result.algorithm == "greedy"
    assert len(result.transfers) == 14
    after = _apply_transfers({b.participant_id: b.net_cents for b in result.balances}, result.transfers)
    assert all(val == 0 for val in after.values())


def test_partial_participant_split_beer_example():
    people = _make_people(["Juan", "Pilar", "Marta", "Carlos"])
    # Food: 40€ split among all 4 (10€ each)
    # Beer: 20€ split only between Juan and Carlos (10€ each)
    result = compute_settlement(
        participants=people,
        expenses=[
            (1, 4000, None),
            (2, 2000, [1, 4]),
        ],
        expense_labels=[("Comida", None), ("Cerveza", "Bebidas")],
    )
    assert result.total_cents == 6000
    by_name = {b.name: b for b in result.balances}
    assert by_name["Juan"].share_cents == 2000
    assert by_name["Carlos"].share_cents == 2000
    assert by_name["Pilar"].share_cents == 1000
    assert by_name["Marta"].share_cents == 1000
    assert sum(e.amount_cents for e in by_name["Juan"].breakdown) == 2000
    assert [e.label for e in by_name["Juan"].breakdown] == ["Comida", "Cerveza"]
    assert [e.label for e in by_name["Pilar"].breakdown] == ["Comida"]
    assert sum(b.net_cents for b in result.balances) == 0

    after = _apply_transfers({b.participant_id: b.net_cents for b in result.balances}, result.transfers)
    assert all(val == 0 for val in after.values())
