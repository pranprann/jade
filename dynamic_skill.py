import PyPDF2

def execute_task(file_path):
    with open(file_path, 'rb') as file:
        reader = PyPDF2.PdfFileReader(file)
        for i in range(reader.numPages):
            page = reader.getPage(i)
            text = page.extract_text()
            print(text)