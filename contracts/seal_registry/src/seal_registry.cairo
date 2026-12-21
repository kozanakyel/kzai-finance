//! Immutable registry of daily SHA-256 seal roots.  // pragma: allowlist secret
//!
//! Not upgradeable: class hash is fixed at deploy. The cold `owner` (OpenZeppelin
//! Ownable) may only rotate the hot `writer`; it cannot rewrite past seals.

#[starknet::contract]
pub mod SealRegistry {
    use core::num::traits::Zero;
    use openzeppelin_access::ownable::OwnableComponent;
    use starknet::storage::{
        Map, StorageMapReadAccess, StorageMapWriteAccess, StoragePointerReadAccess,
        StoragePointerWriteAccess,
    };
    use starknet::{ContractAddress, get_caller_address};
    use crate::interface::ISealRegistry;

    component!(path: OwnableComponent, storage: ownable, event: OwnableEvent);

    #[abi(embed_v0)]
    impl OwnableMixinImpl = OwnableComponent::OwnableMixinImpl<ContractState>;
    impl OwnableInternalImpl = OwnableComponent::InternalImpl<ContractState>;

    #[derive(Drop, Copy, Serde, starknet::Store)]
    struct Head {
        day: u32,
        root: u256,  // pragma: allowlist secret
    }

    #[storage]
    struct Storage {
        #[substorage(v0)]
        ownable: OwnableComponent::Storage,
        writer: ContractAddress,
        /// `(arena, population, day) -> root`  // pragma: allowlist secret
        roots: Map<(felt252, felt252, u32), u256>,  // pragma: allowlist secret
        /// `(arena, population) -> latest (day, root)`  // pragma: allowlist secret
        heads: Map<(felt252, felt252), Head>,
    }

    #[event]
    #[derive(Drop, starknet::Event)]
    pub enum Event {
        #[flat]
        OwnableEvent: OwnableComponent::Event,
        Sealed: Sealed,
        WriterUpdated: WriterUpdated,
    }

    /// One day sealed onto a chain. `arena` and `day` are indexed for cheap filters.
    #[derive(Drop, starknet::Event)]
    pub struct Sealed {
        #[key]
        pub arena: felt252,
        #[key]
        pub day: u32,
        pub population: felt252,
        pub root: u256,  // pragma: allowlist secret
        pub prev_root: u256,  // pragma: allowlist secret
    }

    #[derive(Drop, starknet::Event)]
    pub struct WriterUpdated {
        #[key]
        pub previous_writer: ContractAddress,
        #[key]
        pub new_writer: ContractAddress,
    }

    pub mod Errors {
        pub const NOT_WRITER: felt252 = 'Caller is not the writer';
        pub const ZERO_ROOT: felt252 = 'Root is zero';  // pragma: allowlist secret
        pub const ZERO_DAY: felt252 = 'Day is zero';
        pub const BAD_PREV_ROOT: felt252 = 'prev_root mismatch';  // pragma: allowlist secret
        pub const DAY_NOT_AFTER: felt252 = 'Day not after head';
        pub const ZERO_WRITER: felt252 = 'Writer is zero';
    }

    #[constructor]
    fn constructor(ref self: ContractState, owner: ContractAddress, writer: ContractAddress) {
        self.ownable.initializer(owner);
        assert(!writer.is_zero(), Errors::ZERO_WRITER);
        self.writer.write(writer);
    }

    #[abi(embed_v0)]
    impl SealRegistryImpl of ISealRegistry<ContractState> {
        fn seal(
            ref self: ContractState,
            arena: felt252,
            population: felt252,
            day: u32,
            prev_root: u256,  // pragma: allowlist secret
            root: u256,  // pragma: allowlist secret
        ) {
            self.assert_only_writer();
            assert(day != 0, Errors::ZERO_DAY);
            assert(root != 0, Errors::ZERO_ROOT);  // pragma: allowlist secret

            let chain = (arena, population);
            let head = self.heads.read(chain);

            if head.day == 0 {
                // Genesis: no prior seal on this chain.
                assert(prev_root == 0, Errors::BAD_PREV_ROOT);  // pragma: allowlist secret
            } else {
                assert(prev_root == head.root, Errors::BAD_PREV_ROOT);  // pragma: allowlist secret
                assert(day > head.day, Errors::DAY_NOT_AFTER);
            }

            self.roots.write((arena, population, day), root);  // pragma: allowlist secret
            self.heads.write(chain, Head { day, root });  // pragma: allowlist secret
            self.emit(Sealed { arena, day, population, root, prev_root });  // pragma: allowlist secret
        }

        fn root_of(  // pragma: allowlist secret
            self: @ContractState, arena: felt252, population: felt252, day: u32,
        ) -> u256 {
            self.roots.read((arena, population, day))  // pragma: allowlist secret
        }

        fn head(self: @ContractState, arena: felt252, population: felt252) -> (u32, u256) {
            let head = self.heads.read((arena, population));
            (head.day, head.root)  // pragma: allowlist secret
        }

        fn writer(self: @ContractState) -> ContractAddress {
            self.writer.read()
        }

        fn set_writer(ref self: ContractState, new_writer: ContractAddress) {
            self.ownable.assert_only_owner();
            assert(!new_writer.is_zero(), Errors::ZERO_WRITER);
            let previous_writer = self.writer.read();
            self.writer.write(new_writer);
            self
                .emit(
                    WriterUpdated { previous_writer, new_writer },
                );
        }
    }

    #[generate_trait]
    impl InternalImpl of InternalTrait {
        fn assert_only_writer(self: @ContractState) {
            assert(get_caller_address() == self.writer.read(), Errors::NOT_WRITER);
        }
    }
}
