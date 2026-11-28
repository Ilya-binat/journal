import os

# Какие файлы можно прикладывать к заданию и какого размера
IMAGE_EXT = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
VIDEO_EXT = {'.mp4', '.webm', '.mov'}
DOC_EXT = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.rtf', '.odt', '.zip'}

MB = 1024 * 1024
MAX_FILES = 10
MAX_SIZE = {'image': 10 * MB, 'video': 100 * MB, 'doc': 20 * MB}
MAX_TOTAL = 200 * MB
KIND_TITLE = {'image': 'Фото', 'video': 'Видео', 'doc': 'Документ'}
ACCEPT = ','.join(sorted(IMAGE_EXT | VIDEO_EXT | DOC_EXT))


# Определяет тип файла
def file_kind(name):
    ext = os.path.splitext(name or "")[1].lower()

    if ext in IMAGE_EXT:
        return 'image'

    if ext in VIDEO_EXT:
        return 'video'

    if ext in DOC_EXT:
        return 'doc'

    return None


def validate_files(files, existing_count=0, existing_size=0):
    errors = []

    if existing_count + len(files) > MAX_FILES:
        errors.append(f'Можно прикрепить не более {MAX_FILES} файлов (Сейчас выбрано {existing_count + len(files)})')
    total = existing_size

    for file in files:
        kind = file_kind(file.name)

        if kind is None:
            errors.append(f'"{file.name}":Этот тип файла не поддерживается')
            continue
        if file.size > MAX_SIZE[kind]:
            errors.append(f'"{file.name}": размер больше {MAX_SIZE[kind] // MB} МБ ({KIND_TITLE[kind].lower()}).')

        total += file.size
    if total > MAX_TOTAL:
        errors.append(f'Общий размер файла больше {MAX_TOTAL//MB} МБ')
    return errors
