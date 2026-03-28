# Development Guidelines for AI Agents

This document defines the development approach and workflow standards for AI agents working on this codebase.

## Project Stack & Testing Framework

- **Language**: Python 3.x (async/await)
- **Test Framework**: pytest with `pytest-asyncio`
- **Database**: PostgreSQL via SQLAlchemy async sessions
- **Architecture**: Repository pattern, Unit of Work, domain services
- **Message Queue**: RabbitMQ
- **All tests are async** — always use `@pytest.mark.asyncio` decorator

## Test Style Rules

### Functions Only — No Test Classes

All tests must be standalone async functions. **Never** use test classes (`class TestXxx`).

```python
# ❌ WRONG: Never use test classes
class TestProductRepository:
    async def test_create(self):
        ...

# ✅ CORRECT: Standalone async test functions
@pytest.mark.asyncio
async def test_create_product(product_repository):
    ...
```

### Always Use `@pytest.mark.asyncio`

Every test function must be decorated with `@pytest.mark.asyncio`. **Never** write sync test functions that wrap async code.

```python
# ❌ WRONG: Sync function wrapping async
def test_create_product(product_repository):
    asyncio.run(some_async_call())

# ❌ WRONG: Missing decorator
async def test_create_product(product_repository):
    ...

# ✅ CORRECT: Async function with pytest.mark.asyncio
@pytest.mark.asyncio
async def test_create_product(product_repository):
    result = await product_repository.create(product)
    assert result.id is not None
```

### Fixtures via `conftest.py`

Repositories and shared dependencies are injected through `conftest.py` fixtures. Use the existing fixture pattern:

```python
# conftest.py
@pytest.fixture(scope="function")
async def session(event_loop):
    """Create a new database session for a test, wrapped in a transaction."""
    async with AsyncSessionLocal() as session:
        trans = await session.begin()
        try:
            yield session
        finally:
            if trans.is_active:
                await trans.rollback()
            await session.close()

@pytest.fixture(scope="function")
def product_repository(session):
    return ProductRepository(session)
```

Tests receive fixtures as function parameters:

```python
@pytest.mark.asyncio
async def test_get_product(product_repository):
    # product_repository is injected from conftest.py
    result = await product_repository.get(some_id)
    assert result is not None
```

### Session-Scoped Event Loop

The project uses a single event loop for the entire test session:

```python
@pytest.fixture(scope="session")
def event_loop():
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    with contextlib.suppress(Exception):
        loop.close()
```

### UnitOfWork for Integration Tests

When testing handlers or services that need their own database sessions (not the test transaction), use `UnitOfWork`:

```python
@pytest.mark.asyncio
async def test_handler_integration():
    async with UnitOfWork() as uow:
        repo = ChatInternalStateRepository(uow.session)
        service = ChatInternalStateService(repo)
        state = await service.get_latest_by_specification(specification_id)
```

### Logging Pattern

Use the project's structured logger for test output:

```python
from app.infra.libs.logger import logger

logger.info({
    "message": "Starting test",
    "specification_id": specification_id,
})
```

### Error/Exception Testing

Use `pytest.raises` for expected exceptions:

```python
@pytest.mark.asyncio
async def test_get_not_found(skill_thread_state_repository):
    random_id = uuid.uuid4()
    with pytest.raises(NotFoundError):
        await skill_thread_state_repository.get(random_id)
```

### Standalone Runner Pattern

For tests that also need to run directly (debugging), add a standalone async function at the bottom:

```python
# Standalone test function (not decorated, not discovered by pytest)
async def test_handler_standalone():
    """
    Usage:
        python -c "import asyncio; from tests.integration_tests.module import test_handler_standalone; asyncio.run(test_handler_standalone())"
    """
    await test_actual_test_function()

if __name__ == "__main__":
    asyncio.run(test_handler_standalone())
```

---

## Bug Fix Workflow

When fixing bugs, always follow this **Test-Driven Bug Fix** approach:

### 1. Reproduce First, Fix Second

**Write a test that asserts CORRECT behavior**
- The test should expect what the code SHOULD do, not what it currently does
- This test will FAIL because the bug prevents correct behavior
- DO NOT write a test that "passes because the bug exists"

**NEVER** attempt to fix a bug without first writing a (failing) test that reproduces it.

```
Bug Report → Write Failing Test → Get Approval → Fix Bug → Verify Test Passes
```

### 2. Test Requirements for Bug Fixes

A proper bug reproduction test must:

1. **Fail before the fix** — The test must assert the *correct* behavior (not the buggy behavior)
2. **Pass after the fix** — The same test passes once the bug is fixed
3. **Be isolated** — Test only the specific buggy behavior, not unrelated functionality
4. **Document the bug** — Include comments explaining:
   - What the bug is
   - Why it happens (root cause)
   - What the expected behavior should be

### 3. The Golden Rule: Tests Assert Expectations, Not Observations

**A test must assert what the code SHOULD do, not what it CURRENTLY does.**

Think of it this way:
- ❌ **Observation test**: "The code currently does X" → passes now, fails after fix (USELESS)
- ✅ **Expectation test**: "The code should do Y" → fails now, passes after fix (CORRECT)

### 4. Example: Correct Bug Test Structure

```python
# ❌ WRONG: Asserting the buggy behavior exists
# This test PASSES with the bug and FAILS after the fix — completely backwards!
@pytest.mark.asyncio
async def test_bug_callback_does_not_dispatch(repository):
    result = await repository.get_active_by_specification(spec_id, user_id)
    assert result is None  # Passes because bug exists — useless

# ✅ CORRECT: Asserting the CORRECT behavior that should happen
# This test FAILS with the bug and PASSES after the fix
@pytest.mark.asyncio
async def test_should_return_active_thread(skill_thread_state_repository):
    # ... setup active thread ...
    result = await skill_thread_state_repository.get_active_by_specification_and_user(
        specification_id, user_id
    )
    assert result is not None  # Fails because bug prevents this
    assert result.thread_status == SkillThreadStatus.ACTIVE
```

### 5. Common Mistake: Confusing "Demonstrating Bug" with "Failing Test"

**"Demonstrating the bug exists"** and **"writing a failing test"** are NOT the same thing:

| Approach | What it does | Before Fix | After Fix | Useful? |
|----------|--------------|------------|-----------|---------|
| "Bug demonstration" test | Asserts buggy behavior is present | ✅ PASSES | ❌ FAILS | ❌ NO |
| Proper failing test | Asserts correct behavior should happen | ❌ FAILS | ✅ PASSES | ✅ YES |

The test should **fail because the bug prevents correct behavior**, not pass because the bug exists.

### 6. Approval Workflow

1. **Write the failing test** and run it to confirm it fails
2. **Show the test output** to the user demonstrating the failure
3. **Get explicit approval** before proceeding with the fix
4. **Apply the fix** and run the test again
5. **Verify the test passes** after the fix

---

## Code Quality Standards

### Pydantic for Schemas

All application schemas and structured response models must use Pydantic `BaseModel`.

- Use `BaseModel` for DTOs, provider response wrappers, and typed payload contracts
- Do not introduce dataclasses for schema/response objects
- If a structured payload has nested parts, prefer nested Pydantic models over raw dicts when the shape is known

### Testing Strategy: Real Services Over Mocks

**Prefer real services. Use mocks only as a last resort.**

When writing tests, follow this priority order:

1. **Integration tests with real services** (PREFERRED)
   - Use real database connections via `AsyncSessionLocal` and session fixtures
   - Use `UnitOfWork` for service-level integration tests
   - Tests reflect actual production behavior

2. **Mocks only when necessary**
   - External API calls that can't be made in tests
   - Services with prohibitive setup requirements (RabbitMQ connections, Redis, etc.)
   - Time-sensitive operations (timers, delays)

```python
# ❌ WRONG: Mocking repositories unnecessarily
mock_repo = MagicMock()
mock_repo.create.return_value = SkillThreadState(id=uuid4())

# ✅ CORRECT: Use real repository from fixture
@pytest.mark.asyncio
async def test_create_skill_thread_state(skill_thread_state_repository):
    state = SkillThreadState(
        specification_id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        skill_id="edr-expert",
        skill_category="security",
        thread_status=SkillThreadStatus.STARTED,
    )
    saved_state = await skill_thread_state_repository.create(state)
    assert saved_state.id is not None
```

**Why real services matter:**
- Mocks can drift from actual implementation behavior
- Real services catch integration issues mocks would miss
- Database constraints and cascades are actually tested
- Your test proves the code works, not that mocks behave as expected

### Transaction Rollback for Test Isolation

The session fixture wraps each test in a transaction that rolls back automatically. This means:
- No manual cleanup needed for repository-level tests
- Each test starts with a clean state
- No leftover data between tests

For integration tests using `UnitOfWork` (which creates their own sessions), track and clean up created entities manually if needed.

### Test File Organization

- Place integration tests in `tests/integration_tests/` with subdirectories by domain
- Place unit tests in `tests/` or `tests/unit/`
- Name test files descriptively: `test_<feature>.py` or `test_<feature>_integration.py`
- Each test file should have an `__init__.py` in its directory
- Use clear, descriptive function names: `test_<what_it_does>`

### Critical: Test the Real Code, Not Simulations

**NEVER** write tests that simulate buggy behavior in isolation. Tests must exercise the actual repository/service/handler being tested.

```python
# ❌ WRONG: Simulating the bug pattern with hardcoded data
@pytest.mark.asyncio
async def test_should_find_active_thread():
    # Manually constructing what the buggy code would produce
    result = None  # Simulating the bug
    assert result is None  # This test is useless

# ✅ CORRECT: Testing the actual repository behavior
@pytest.mark.asyncio
async def test_should_find_active_thread(skill_thread_state_repository):
    spec_id = uuid.uuid4()
    user_id = uuid.uuid4()
    state = SkillThreadState(
        specification_id=spec_id,
        user_id=user_id,
        skill_id="edr-expert",
        thread_status=SkillThreadStatus.ACTIVE,
    )
    await skill_thread_state_repository.create(state)

    result = await skill_thread_state_repository.get_active_by_specification_and_user(
        spec_id, user_id
    )
    assert result is not None
    assert result.thread_status == SkillThreadStatus.ACTIVE
```

### Running Tests

```bash
# Run all tests with output
pytest -s

# Run specific test file
pytest tests/integration_tests/agent_handlers/test_update_spec_handler_integration.py -v -s

# Run with coverage
coverage run -m pytest
coverage report -m
```

---

## Development Checklist

Before submitting any bug fix:

- [ ] Wrote an async test (with `@pytest.mark.asyncio`) that fails before the fix
- [ ] Test uses real services/repositories (no unnecessary mocks)
- [ ] Test is a standalone function (no test classes)
- [ ] Got user approval for the approach
- [ ] Applied the minimal fix required
- [ ] Verified test passes after fix
- [ ] Ran full test suite to check for regressions (`pytest -s`)
- [ ] Added comments explaining the fix if non-obvious
