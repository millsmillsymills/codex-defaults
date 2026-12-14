"""Require successful results for the starter examples, even if discovery skips them."""

import unittest


class ExampleResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.missing = {
            "test_examples.DefaultsTests.test_direct_destructive_commands_deny_without_echo",
            "test_examples.DefaultsTests.test_hook_example_invocation_from_subdirectory_with_spaces",
            "test_examples.DefaultsTests.test_hook_example_outside_a_repository_blocks_with_a_reason",
            "test_examples.DefaultsTests.test_hook_example_without_python3_names_it_instead_of_exiting_127",
            "test_examples.DefaultsTests.test_malformed_input_denies_without_echoing",
            "test_examples.DefaultsTests.test_ordinary_commands_produce_no_decision",
            "test_examples.DefaultsTests.test_other_tool_type_is_not_interpreted_as_shell",
            "test_examples.DefaultsTests.test_public_config_is_minimal_and_offline",
        }

    def addSuccess(self, test):
        super().addSuccess(test)
        self.missing.discard(test.id())

    def wasSuccessful(self):
        return super().wasSuccessful() and not self.missing

    def printErrors(self):
        super().printErrors()
        for name in sorted(self.missing):
            self.stream.writeln(f"No passing result for {name}")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(resultclass=ExampleResult, verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
