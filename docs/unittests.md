# Unit tests in Jurassic Park

A number of the randomizer's packages have have automated unit tests.  These are implemented using the built-in unittest module and can be run through either unittest or pytest.

## Installing pytest

If using pytest as the test runner, pytest will need to be installed. `pip install pytest`

## Running unit tests

The following commands will detail how to run unit tests.

### Runn all unit tests
From the top level of the repo, run:

`pytest test/`

For verbose output, run:

`pytest test/ -v`

### Run  specific unit tests
Individual unit tests or unit test files/classes can be run with the following commands. Using the ItemFillIntegrationTests as an example:

Run all unit tests in a file:

`pytest tests/itemfill/test_fill_integration.py`

Run all unit tests in a specific class within the file:

`pytest tests/itemfill/test_fill_integration.py::ItemFillIntegrationTests`

Run an individual unit test within a class:

`pytest tests/itemfill/test_fill_integration.py::ItemFillIntegrationTests::test_randomized_maps_are_completable`
