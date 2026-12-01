from rest_framework.pagination import CursorPagination, PageNumberPagination


class StandardPagination(PageNumberPagination):
    """Default for every list endpoint.

    ``?page=2&page_size=50`` — ``PAGE_SIZE`` in settings is the default size,
    ``max_page_size`` the ceiling a client can ask for.
    """

    page_size_query_param = "page_size"
    max_page_size = 100


class LargePagination(StandardPagination):
    page_size = 100
    max_page_size = 500


class TimelinePagination(CursorPagination):
    """For feeds: stable under inserts, but no page numbers or total count."""

    page_size_query_param = "page_size"
    max_page_size = 100
    ordering = "-created_on"
