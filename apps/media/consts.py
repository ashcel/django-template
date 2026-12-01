KILOBYTE = 1024

MEDIA_TYPE_IMAGE = "image"
MEDIA_TYPE_VIDEO = "video"
MEDIA_TYPE_AUDIO = "audio"
MEDIA_TYPE_3D = "3d"
MEDIA_TYPE_DOCUMENT = "document"

MEDIA_TYPE_LIST = [
    MEDIA_TYPE_IMAGE,
    MEDIA_TYPE_VIDEO,
    MEDIA_TYPE_AUDIO,
    MEDIA_TYPE_3D,
    MEDIA_TYPE_DOCUMENT,
]

MEDIA_TYPE_CHOICES = [[s, s] for s in MEDIA_TYPE_LIST]

MEDIA_ACCEPTED_IMAGE = [
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/apng",
    "image/webp",
]
MEDIA_ACCEPTED_VIDEO = ["application/mp4", "video/mp4", "video/webm"]
MEDIA_ACCEPTED_AUDIO = ["audio/mpeg", "audio/x-wav"]
MEDIA_ACCEPTED_3D = [
    "model/obj",
    "model/gltf-binary",
    "model/gltf+json",
]
MEDIA_ACCEPTED_DOCUMENTS = [
    "application/pdf",
    "application/msword",
    "application/vnd.ms-word",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
]

ALL_MEDIA_ACCEPTED = (
    MEDIA_ACCEPTED_VIDEO + MEDIA_ACCEPTED_AUDIO + MEDIA_ACCEPTED_3D + MEDIA_ACCEPTED_IMAGE + MEDIA_ACCEPTED_DOCUMENTS
)

MEDIA_METADATA_ORIGINAL_FILENAME = "original_filename"
MEDIA_METADATA_WIDTH = "width"
MEDIA_METADATA_HEIGHT = "height"
MEDIA_METADATA_DURATION = "duration"
MEDIA_METADATA_PAGES = "pages"
MEDIA_METADATA_EXTENSION = "extension"

MEDIA_METADATA_FIELDS = [
    MEDIA_METADATA_ORIGINAL_FILENAME,
    MEDIA_METADATA_WIDTH,
    MEDIA_METADATA_HEIGHT,
    MEDIA_METADATA_DURATION,
    MEDIA_METADATA_PAGES,
    MEDIA_METADATA_EXTENSION,
]

MEDIA_MAX_SIZE_VIDEO = 500 * (KILOBYTE * KILOBYTE)
MEDIA_MAX_SIZE_3D = 100 * (KILOBYTE * KILOBYTE)
MEDIA_MAX_SIZE_AUDIO = 50 * (KILOBYTE * KILOBYTE)
MEDIA_MAX_SIZE_DEFAULT = 25 * (KILOBYTE * KILOBYTE)

MAX_AVATAR_SIZE = 400

IMAGE_TYPE_RECTANGLE = "rectangle"
IMAGE_TYPE_SQUARE = "square"
IMAGE_TYPE_VERTICAL_RECTANGLE = "vertical_rectangle"
IMAGE_TYPE_LEADERBOARD = "leaderboard"

IMAGE_TYPE_LIST = [
    IMAGE_TYPE_RECTANGLE,
    IMAGE_TYPE_SQUARE,
    IMAGE_TYPE_VERTICAL_RECTANGLE,
    IMAGE_TYPE_LEADERBOARD,
]

IMAGE_TYPE_CHOICES = [[s, s] for s in IMAGE_TYPE_LIST]

MEDIA_STATUS_READY = "ready"
MEDIA_STATUS_UPLOADING = "uploading"
MEDIA_STATUS_PROCESSING = "processing"
MEDIA_STATUS_ERROR = "error"

MEDIA_STATUS_LIST = [
    MEDIA_STATUS_READY,
    MEDIA_STATUS_UPLOADING,
    MEDIA_STATUS_PROCESSING,
    MEDIA_STATUS_ERROR,
]
MEDIA_STATUS_CHOICES = [[s, s] for s in MEDIA_STATUS_LIST]

THUMBNAIL_SIZE = (700, 700)

PLACEHOLDER_THUMBNAIL_URL = "https://via.placeholder.com/300x200"
