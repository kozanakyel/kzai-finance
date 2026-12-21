//! Public ABI of the immutable SealRegistry.
//!
//! One chain per `(arena, population)`. `arena` / `population` are short-string
//! felts (e.g. `BTCUSDT`, `crowd-v3`); `day` is `YYYYMMDD` as `u32`; roots are  // pragma: allowlist secret
//! SHA-256 digests as Starknet `u256` (`high << 128 | low`).

use starknet::ContractAddress;

#[starknet::interface]
pub trait ISealRegistry<TContractState> {
    /// Append one day's root. Caller must be the configured writer.  // pragma: allowlist secret
    ///
    /// Invariants: non-zero `day` and `root`; genesis requires `prev_root == 0`  // pragma: allowlist secret
    /// and an empty head; every later seal requires `prev_root == head.root`  // pragma: allowlist secret
    /// and `day > head.day`.
    fn seal(
        ref self: TContractState,
        arena: felt252,
        population: felt252,
        day: u32,
        prev_root: u256,  // pragma: allowlist secret
        root: u256,  // pragma: allowlist secret
    );

    /// Stored root for `(arena, population, day)`, or `0` if never sealed.  // pragma: allowlist secret
    fn root_of(  // pragma: allowlist secret
        self: @TContractState, arena: felt252, population: felt252, day: u32,
    ) -> u256;

    /// Latest `(day, root)` for the chain, or `(0, 0)` before genesis.  // pragma: allowlist secret
    fn head(self: @TContractState, arena: felt252, population: felt252) -> (u32, u256);

    /// Hot key allowed to call `seal`. Rotated by the owner only.
    fn writer(self: @TContractState) -> ContractAddress;

    /// Owner-only rotation of the writer. Rejects the zero address.
    fn set_writer(ref self: TContractState, new_writer: ContractAddress);
}
