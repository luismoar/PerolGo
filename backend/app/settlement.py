from dataclasses import dataclass

EXACT_LIMIT = 12


@dataclass(frozen=True)
class ParticipantInfo:
    id: int
    name: str
    color: str


@dataclass(frozen=True)
class ShareBreakdownEntry:
    label: str
    amount_cents: int
    group_label: str | None = None


@dataclass(frozen=True)
class BalanceResult:
    participant_id: int
    name: str
    color: str
    paid_cents: int
    share_cents: int
    net_cents: int
    breakdown: tuple[ShareBreakdownEntry, ...] = ()


@dataclass(frozen=True)
class TransferResult:
    from_id: int
    from_name: str
    from_color: str
    to_id: int
    to_name: str
    to_color: str
    amount_cents: int


@dataclass(frozen=True)
class SettlementResult:
    total_cents: int
    participant_count: int
    average_share_cents: int
    unassigned_expense_cents: int
    algorithm: str
    balances: list[BalanceResult]
    transfers: list[TransferResult]


def _settle_greedy(entries: list[tuple[ParticipantInfo, int]]) -> list[TransferResult]:
    debtors: list[list] = [[info, -net] for info, net in entries if net < 0]
    creditors: list[list] = [[info, net] for info, net in entries if net > 0]

    debtors.sort(key=lambda item: (-item[1], item[0].id))
    creditors.sort(key=lambda item: (-item[1], item[0].id))

    transfers: list[TransferResult] = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        debtor_info, owed = debtors[i]
        creditor_info, due = creditors[j]
        amount = min(owed, due)
        if amount > 0:
            transfers.append(
                TransferResult(
                    from_id=debtor_info.id,
                    from_name=debtor_info.name,
                    from_color=debtor_info.color,
                    to_id=creditor_info.id,
                    to_name=creditor_info.name,
                    to_color=creditor_info.color,
                    amount_cents=amount,
                )
            )
        debtors[i][1] -= amount
        creditors[j][1] -= amount
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1

    return transfers


def _settle_exact(entries: list[tuple[ParticipantInfo, int]]) -> list[TransferResult]:
    """
    Minimize transfer count by partitioning non-zero balances into the maximum
    number of disjoint zero-sum subsets (bitmask DP). A zero-sum subset of size k
    always settles in at most k - 1 transfers, so maximizing subset count gives
    the mathematically minimum number of transfers.
    """
    m = len(entries)
    full_mask = (1 << m) - 1

    subset_sum = [0] * (1 << m)
    for mask in range(1, 1 << m):
        lsb = mask & -mask
        idx = lsb.bit_length() - 1
        subset_sum[mask] = subset_sum[mask ^ lsb] + entries[idx][1]

    dp = [0] * (1 << m)
    choice = [0] * (1 << m)

    for mask in range(1, 1 << m):
        if subset_sum[mask] != 0:
            continue
        dp[mask] = 1
        choice[mask] = mask

        # Iterate proper non-empty submasks of mask containing its lowest set bit
        # to avoid evaluating symmetric splits twice.
        lsb = mask & -mask
        sub = (mask - 1) & mask
        while sub > 0:
            if (sub & lsb) and subset_sum[sub] == 0:
                rest = mask ^ sub
                if dp[rest] > 0 and 1 + dp[rest] > dp[mask]:
                    dp[mask] = 1 + dp[rest]
                    choice[mask] = sub
            sub = (sub - 1) & mask

    transfers: list[TransferResult] = []
    remaining = full_mask
    while remaining > 0:
        group_mask = choice[remaining] if choice[remaining] else remaining
        group = [entries[i] for i in range(m) if (group_mask >> i) & 1]
        transfers.extend(_settle_greedy(group))
        remaining ^= group_mask

    transfers.sort(key=lambda t: (-t.amount_cents, t.from_id, t.to_id))
    return transfers


def compute_settlement(
    participants: list[ParticipantInfo],
    expenses: list[tuple[int | None, int] | tuple[int | None, int, list[int] | None]],
    payments: list[tuple[int, int, int]] | None = None,
    expense_labels: list[tuple[str, str | None]] | None = None,
) -> SettlementResult:
    ordered = sorted(participants, key=lambda p: p.id)
    participant_ids = {p.id for p in ordered}
    ordered_ids = [p.id for p in ordered]

    paid_by_id: dict[int, int] = {p.id: 0 for p in ordered}
    share_by_id: dict[int, int] = {p.id: 0 for p in ordered}
    breakdown_by_id: dict[int, list[ShareBreakdownEntry]] = {p.id: [] for p in ordered}
    settled_delta_by_id: dict[int, int] = {p.id: 0 for p in ordered}
    unassigned_expense_cents = 0
    total_cents = 0

    for exp_idx, expense in enumerate(expenses):
        if len(expense) == 3:
            payer_id, amount_cents, raw_split_ids = expense
        else:
            payer_id, amount_cents = expense
            raw_split_ids = None

        if amount_cents <= 0:
            continue
        if payer_id is not None and payer_id in participant_ids:
            paid_by_id[payer_id] += amount_cents
            total_cents += amount_cents

            if raw_split_ids:
                valid_set = {pid for pid in raw_split_ids if pid in participant_ids}
                beneficiaries = [pid for pid in ordered_ids if pid in valid_set] if valid_set else ordered_ids
            else:
                beneficiaries = ordered_ids

            if beneficiaries:
                label, group_label = (
                    expense_labels[exp_idx]
                    if expense_labels and exp_idx < len(expense_labels)
                    else ("Gasto", None)
                )
                b_count = len(beneficiaries)
                b_base = amount_cents // b_count
                b_rem = amount_cents % b_count
                for idx, bid in enumerate(beneficiaries):
                    part = b_base + (1 if idx < b_rem else 0)
                    share_by_id[bid] += part
                    breakdown_by_id[bid].append(
                        ShareBreakdownEntry(label=label, amount_cents=part, group_label=group_label)
                    )
        else:
            unassigned_expense_cents += amount_cents

    for from_id, to_id, amount_cents in payments or []:
        if amount_cents > 0 and from_id in participant_ids and to_id in participant_ids and from_id != to_id:
            settled_delta_by_id[from_id] += amount_cents
            settled_delta_by_id[to_id] -= amount_cents

    count = len(ordered)
    if count == 0:
        return SettlementResult(
            total_cents=total_cents,
            participant_count=0,
            average_share_cents=0,
            unassigned_expense_cents=unassigned_expense_cents,
            algorithm="exact",
            balances=[],
            transfers=[],
        )

    average_share_cents = round(total_cents / count)

    balances: list[BalanceResult] = []
    nonzero_entries: list[tuple[ParticipantInfo, int]] = []

    for info in ordered:
        share_cents = share_by_id[info.id]
        paid = paid_by_id[info.id]
        net = paid - share_cents + settled_delta_by_id[info.id]
        balances.append(
            BalanceResult(
                participant_id=info.id,
                name=info.name,
                color=info.color,
                paid_cents=paid,
                share_cents=share_cents,
                net_cents=net,
                breakdown=tuple(breakdown_by_id[info.id]),
            )
        )
        if net != 0:
            nonzero_entries.append((info, net))

    if len(nonzero_entries) <= 1:
        transfers: list[TransferResult] = []
        algorithm = "exact"
    elif len(nonzero_entries) <= EXACT_LIMIT:
        transfers = _settle_exact(nonzero_entries)
        algorithm = "exact"
    else:
        transfers = _settle_greedy(nonzero_entries)
        algorithm = "greedy"

    return SettlementResult(
        total_cents=total_cents,
        participant_count=count,
        average_share_cents=average_share_cents,
        unassigned_expense_cents=unassigned_expense_cents,
        algorithm=algorithm,
        balances=balances,
        transfers=transfers,
    )
