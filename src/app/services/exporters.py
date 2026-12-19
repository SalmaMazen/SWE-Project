import csv
import io
from abc import ABC, abstractmethod

class ResultsExporter(ABC):
    mimetype = "application/octet-stream"
    extension = ""

    @abstractmethod
    def export(self, headers, rows):
        ...

class CsvExporter(ResultsExporter):
    mimetype = "text/csv"
    extension = "csv"

    def export(self, headers, rows):
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(headers)
        writer.writerows(rows)
        return out.getvalue().encode("utf-8-sig")