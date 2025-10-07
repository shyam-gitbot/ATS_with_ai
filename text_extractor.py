def extract_text_from_file():
    # importing required modules
    from pypdf import PdfReader

    # creating a pdf reader object
    file_path = 'Sample-Resume.pdf'  # Change this to your file path

    if file_path.endswith('.pdf'):
        reader = PdfReader(file_path)

        # printing number of pages in pdf file
        print(f"Number of pages in PDF: {len(reader.pages)}")

        # getting a specific page from the pdf file
        text = ""
        for page in reader.pages:
            text += page.extract_text()

        # extracting text from page
        # text = page.extract_text()

        # saving the text to a file
        with open(f'{file_path}.txt', 'w') as f:
            f.write(text)

    elif file_path.endswith('.docx'):
        import docx2txt

        text = docx2txt.process(file_path)

        # saving the text to a file
        with open(f'{file_path}.txt', 'w') as f:
            f.write(text)

if __name__ == "__main__":
    extract_text_from_file()  # Function to extract text from PDF or DOCX files and save it to a text file
