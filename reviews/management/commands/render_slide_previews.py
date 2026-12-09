"""Render slide pictures for decks that do not have them yet (or all with --all)."""
from django.core.management.base import BaseCommand

from reviews.models import Deck
from reviews.runner import render_previews


class Command(BaseCommand):
    help = "Render slide preview PNGs for existing decks."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="Re-render decks that already have previews.")

    def handle(self, *args, **options):
        decks = Deck.objects.all() if options["all"] else Deck.objects.filter(slide_previews=0)
        for deck in decks:
            count = render_previews(deck)
            self.stdout.write(f"deck {deck.pk} {deck.title!r}: {count} slide pictures")
