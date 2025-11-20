# journal/templatetags/journal_filters.py

from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Позволяет получать значение из словаря по ключу в шаблоне."""
    return dictionary.get(key)