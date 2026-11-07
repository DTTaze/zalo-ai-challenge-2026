from src.agents.agent import _compact_readme_at_line


def test_readme_compaction_keeps_whole_rules():
    readme = "# Shop\n## Quy ước\n- Quy đổi đơn vị theo từng sản phẩm.\n- Quy tắc rất dài.\n"
    compact = _compact_readme_at_line(readme, len("# Shop\n## Quy ước\n- Quy đổi đơn vị theo từng sản phẩm.\n"))
    assert "- Quy đổi đơn vị theo từng sản phẩm." in compact
    assert "- Quy tắc rất dài." not in compact
    assert "## Quy ư\n" not in compact
