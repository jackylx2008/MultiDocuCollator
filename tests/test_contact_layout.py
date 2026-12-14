"""需求单排版回归：业务字段、包成员及非空尾段落不能因修复而丢失。"""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.shared import Inches

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from multidocu_collator.modules.document_generator import (
    W, _compact_table_trailing_paragraph, _parse_preserving_namespaces,
    generate_contact_docx, update_contact_content,
)
from multidocu_collator.modules.docx_parser import parse_docx


class ContactLayoutTests(unittest.TestCase):
    def test_generate_and_repeated_update_preserve_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "template.docx"
            doc = Document()
            table = doc.add_table(rows=1, cols=1)
            cell = table.cell(0, 0)
            cell.text = "资料编号"
            number = cell.add_paragraph("暖通-001")
            number.paragraph_format.first_line_indent = Inches(.73)
            for text in ("工程名称", "示例工程", "日期", "2026年12月14日",
                         "致(单位)：示例单位", "事由：原事由", "内容："):
                cell.add_paragraph(text)
            cell.add_paragraph().add_run("原内容").underline = True
            for text in ("备注：示例备注", "以下空白", "", "抄送：示例单位", "签字："):
                cell.add_paragraph(text)
            doc.add_paragraph()
            doc.save(source)
            with ZipFile(source, "a", ZIP_DEFLATED) as archive:
                archive.writestr("custom/preserved.bin", b"unchanged")
            for number in ("暖通-001", "暖通空调及弱电-002"):
                output = root / "generated.docx"
                generate_contact_docx(
                    source, output, document_no=number, document_date=date(2026, 12, 14),
                    recipient="示例收件单位", subject="示例主题", requirement_content="第一条\n第二条",
                )
                before = parse_docx(output)
                for index in range(2):
                    updated = root / f"updated-{index}.docx"
                    update_contact_content(output, updated, requirement_content=before.requirement_content)
                    output = updated
                    self.assertEqual(parse_docx(output), before)
                with ZipFile(output) as archive:
                    self.assertEqual(archive.read("custom/preserved.bin"), b"unchanged")
                result = Document(output)
                self.assertEqual(result.tables[0].cell(0, 0).paragraphs[1].text, number)
                self.assertEqual(result.paragraphs[-1].paragraph_format.line_spacing.pt, 1)

    def test_trailing_content_is_never_compacted(self):
        for content in ("必须保留的附件说明", None):
            doc = Document()
            doc.add_table(rows=1, cols=1)
            paragraph = doc.add_paragraph(content)
            if content is None:
                paragraph.add_run().add_break()
            xml = doc._element.xml.encode()
            document = _parse_preserving_namespaces(xml)
            trailing = document.find(f"{W}body")[-2]
            from xml.etree import ElementTree as ET
            before = ET.tostring(trailing)
            _compact_table_trailing_paragraph(document)
            self.assertEqual(ET.tostring(trailing), before)


if __name__ == "__main__":
    unittest.main()
