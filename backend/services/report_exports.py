import csv
from io import BytesIO, StringIO

import xlsxwriter

from backend.schemas.reports import CategoryReadings


HEADERS = ['category', 'completed_books', 'avg_rating']


def generate_csv(data: list[CategoryReadings]) -> bytes:
    output = StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(HEADERS)
    for row in data:
        category = row.category
        # Не позволяем названию категории стать формулой в Excel.
        if category.lstrip().startswith(('=', '+', '-', '@')):
            category = "'" + category
        writer.writerow([category, row.completed_books, row.avg_rating])
    return output.getvalue().encode('utf-8-sig')


def generate_excel(data: list[CategoryReadings]) -> bytes:
    output = BytesIO()
    with xlsxwriter.Workbook(output, {'in_memory': True}) as workbook:
        sheet = workbook.add_worksheet('Прочтения по категориям')
        header_format = workbook.add_format({
            'bold': True, 'bg_color': '#D9E1F2', 'border': 1,
        })
        number_format = workbook.add_format({'num_format': '0'})
        rating_format = workbook.add_format({'num_format': '0.00'})
        sheet.write_row(0, 0, HEADERS, header_format)
        for index, row in enumerate(data, start=1):
            sheet.write_string(index, 0, row.category)
            sheet.write_number(index, 1, row.completed_books, number_format)
            if row.avg_rating is None:
                sheet.write_blank(index, 2, None, rating_format)
            else:
                sheet.write_number(index, 2, row.avg_rating, rating_format)
        width = max([len(HEADERS[0]), *(len(row.category) for row in data)])
        sheet.set_column(0, 0, min(width + 2, 70))
        sheet.set_column(1, 1, len(HEADERS[1]) + 2)
        sheet.set_column(2, 2, len(HEADERS[2]) + 2)
    return output.getvalue()
