from validators import is_valid_title


def test_normal_title():
    assert is_valid_title("Introduction to Python") is True


def test_empty_title():
    assert is_valid_title("") is False


def test_only_spaces_title():
    assert is_valid_title("     ") is False


def test_title_199_characters():
    assert is_valid_title("a" * 199) is True


def test_title_200_characters():
    assert is_valid_title("a" * 200) is True


def test_title_201_characters():
    assert is_valid_title("a" * 201) is False