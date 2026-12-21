use core::num::traits::Zero;
use seal_registry::seal_registry::SealRegistry::{
    Event, Errors, Sealed, WriterUpdated,
};
use seal_registry::{ISealRegistryDispatcher, ISealRegistryDispatcherTrait};
use snforge_std::{
    ContractClassTrait, DeclareResultTrait, EventSpyAssertionsTrait, declare, spy_events,
    start_cheat_caller_address, stop_cheat_caller_address,
};
use starknet::ContractAddress;

const ARENA_BTC: felt252 = 'BTCUSDT';
const ARENA_ETH: felt252 = 'ETHUSDT';
const POP_V3: felt252 = 'crowd-v3';
const POP_V2: felt252 = 'crowd-v2';

fn owner() -> ContractAddress {
    0x111.try_into().unwrap()
}

fn writer() -> ContractAddress {
    0x222.try_into().unwrap()
}

fn stranger() -> ContractAddress {
    0x333.try_into().unwrap()
}

fn root(n: u128) -> u256 {  // pragma: allowlist secret
    u256 { low: n, high: 0 }
}

fn deploy() -> ISealRegistryDispatcher {
    let contract = declare("SealRegistry").unwrap().contract_class();
    let mut calldata = array![owner().into(), writer().into()];
    let (address, _) = contract.deploy(@calldata).unwrap();
    ISealRegistryDispatcher { contract_address: address }
}

fn as_writer(dispatcher: ISealRegistryDispatcher) {
    start_cheat_caller_address(dispatcher.contract_address, writer());
}

fn as_owner(dispatcher: ISealRegistryDispatcher) {
    start_cheat_caller_address(dispatcher.contract_address, owner());
}

fn as_stranger(dispatcher: ISealRegistryDispatcher) {
    start_cheat_caller_address(dispatcher.contract_address, stranger());
}

#[test]
fn genesis_seal_and_sequential_seals() {
    let d = deploy();
    as_writer(d);

    assert(d.head(ARENA_BTC, POP_V3) == (0, 0), 'empty head');
    assert(d.root_of(ARENA_BTC, POP_V3, 20261220) == 0, 'unknown day');  // pragma: allowlist secret

    let r1 = root(0xA1);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, r1);
    assert(d.root_of(ARENA_BTC, POP_V3, 20261220) == r1, 'day1 root');  // pragma: allowlist secret
    assert(d.head(ARENA_BTC, POP_V3) == (20261220, r1), 'day1 head');

    let r2 = root(0xA2);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261221, r1, r2);
    assert(d.root_of(ARENA_BTC, POP_V3, 20261221) == r2, 'day2 root');  // pragma: allowlist secret
    assert(d.head(ARENA_BTC, POP_V3) == (20261221, r2), 'day2 head');
    assert(d.root_of(ARENA_BTC, POP_V3, 20261220) == r1, 'day1 intact');  // pragma: allowlist secret
}

#[test]
fn independent_chains_per_arena_population() {
    let d = deploy();
    as_writer(d);

    let btc = root(0xB1);  // pragma: allowlist secret
    let eth = root(0xE1);  // pragma: allowlist secret
    let v2 = root(0xC2);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, btc);
    d.seal(ARENA_ETH, POP_V3, 20261220, 0, eth);
    d.seal(ARENA_BTC, POP_V2, 20261220, 0, v2);

    assert(d.head(ARENA_BTC, POP_V3) == (20261220, btc), 'btc v3');
    assert(d.head(ARENA_ETH, POP_V3) == (20261220, eth), 'eth v3');
    assert(d.head(ARENA_BTC, POP_V2) == (20261220, v2), 'btc v2');
}

#[test]
#[should_panic(expected: 'prev_root mismatch')]  // pragma: allowlist secret
fn reject_wrong_prev_root() {  // pragma: allowlist secret
    let d = deploy();
    as_writer(d);
    let r1 = root(0x11);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, r1);
    d.seal(ARENA_BTC, POP_V3, 20261221, root(0x99), root(0x12));  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'prev_root mismatch')]  // pragma: allowlist secret
fn reject_nonzero_prev_root_on_genesis() {  // pragma: allowlist secret
    let d = deploy();
    as_writer(d);
    d.seal(ARENA_BTC, POP_V3, 20261220, root(0x1), root(0x2));  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'Day not after head')]
fn reject_same_day() {
    let d = deploy();
    as_writer(d);
    let r1 = root(0x11);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, r1);
    d.seal(ARENA_BTC, POP_V3, 20261220, r1, root(0x12));  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'Day not after head')]
fn reject_older_day() {
    let d = deploy();
    as_writer(d);
    let r1 = root(0x11);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261221, 0, r1);
    d.seal(ARENA_BTC, POP_V3, 20261220, r1, root(0x12));  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'Root is zero')]  // pragma: allowlist secret
fn reject_zero_root() {  // pragma: allowlist secret
    let d = deploy();
    as_writer(d);
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, 0);
}

#[test]
#[should_panic(expected: 'Day is zero')]
fn reject_zero_day() {
    let d = deploy();
    as_writer(d);
    d.seal(ARENA_BTC, POP_V3, 0, 0, root(0x1));  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'Caller is not the writer')]
fn reject_non_writer() {
    let d = deploy();
    as_stranger(d);
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, root(0x1));  // pragma: allowlist secret
}

#[test]
fn owner_rotates_writer() {
    let d = deploy();
    assert(d.writer() == writer(), 'initial writer');

    as_owner(d);
    let next = stranger();
    d.set_writer(next);
    stop_cheat_caller_address(d.contract_address);
    assert(d.writer() == next, 'rotated');

    start_cheat_caller_address(d.contract_address, next);
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, root(0x55));  // pragma: allowlist secret
    assert(d.root_of(ARENA_BTC, POP_V3, 20261220) == root(0x55), 'new writer sealed');  // pragma: allowlist secret
}

#[test]
#[should_panic(expected: 'Caller is not the owner')]
fn reject_non_owner_set_writer() {
    let d = deploy();
    as_stranger(d);
    d.set_writer(stranger());
}

#[test]
fn sealed_event_emission() {
    let d = deploy();
    let mut spy = spy_events();
    as_writer(d);

    let r1 = root(0xA1);  // pragma: allowlist secret
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, r1);

    spy
        .assert_emitted(
            @array![
                (
                    d.contract_address,
                    Event::Sealed(
                        Sealed {
                            arena: ARENA_BTC,
                            day: 20261220,
                            population: POP_V3,
                            root: r1,  // pragma: allowlist secret
                            prev_root: 0,  // pragma: allowlist secret
                        },
                    ),
                ),
            ],
        );

    as_owner(d);
    d.set_writer(stranger());
    spy
        .assert_emitted(
            @array![
                (
                    d.contract_address,
                    Event::WriterUpdated(
                        WriterUpdated { previous_writer: writer(), new_writer: stranger() },
                    ),
                ),
            ],
        );
}

#[test]
fn root_of_unknown_day_is_zero() {  // pragma: allowlist secret
    let d = deploy();
    as_writer(d);
    d.seal(ARENA_BTC, POP_V3, 20261220, 0, root(0x1));  // pragma: allowlist secret
    assert(d.root_of(ARENA_BTC, POP_V3, 20261219) == 0, 'gap day');  // pragma: allowlist secret
    assert(d.root_of(ARENA_ETH, POP_V3, 20261220) == 0, 'other arena');  // pragma: allowlist secret
}

#[test]
#[fuzzer(runs: 64)]
fn fuzz_u256_root_round_trip(low: u128, high: u128) {  // pragma: allowlist secret
    // Zero root is rejected by seal; skip that case.  // pragma: allowlist secret
    if low == 0 && high == 0 {
        return;
    }
    let d = deploy();
    as_writer(d);
    let value = u256 { low, high };
    d.seal(ARENA_BTC, POP_V3, 20260101, 0, value);
    let stored = d.root_of(ARENA_BTC, POP_V3, 20260101);  // pragma: allowlist secret
    assert(stored.low == low, 'low mismatch');
    assert(stored.high == high, 'high mismatch');
    let (day, head_root) = d.head(ARENA_BTC, POP_V3);  // pragma: allowlist secret
    assert(day == 20260101, 'head day');
    assert(head_root == value, 'head root');  // pragma: allowlist secret
}

#[test]
fn errors_constants_are_nonempty() {
    assert(!Errors::NOT_WRITER.is_zero(), 'NOT_WRITER');
    assert(!Errors::ZERO_ROOT.is_zero(), 'ZERO_ROOT');  // pragma: allowlist secret
    assert(!Errors::ZERO_DAY.is_zero(), 'ZERO_DAY');
    assert(!Errors::BAD_PREV_ROOT.is_zero(), 'BAD_PREV_ROOT');  // pragma: allowlist secret
    assert(!Errors::DAY_NOT_AFTER.is_zero(), 'DAY_NOT_AFTER');
    assert(!Errors::ZERO_WRITER.is_zero(), 'ZERO_WRITER');
}
