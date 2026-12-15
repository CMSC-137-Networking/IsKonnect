"""Colours, fonts and per-room presentation."""

# Colour palette. Each value is #RRGGBB: red, green and blue, each from 00 to FF.
WIN_BG = "#121212"        # window background (near-black)
CARD = "#50354d"          # panels
INPUT_BG = "#16111D"      # inputs, lists, chat area
CHAT_PANEL_BG = "#251522"
BORDER = "#7b68b8"
# Cream (#FFF4E6). Used for the main text.
TEXT = "#FFF4E6"          # cream
# Very pale mint (#EFFFED). Used for secondary text such as labels and hints.
MUTED = "#EFFFED"         # sage green
# Gold (#FFCF70). The main highlight colour: buttons, your own chat bubbles, and focus borders.
ACCENT = "#FFCF70"     # gold
# A darker purple for hovered accent buttons.
ACCENT_HOVER = "#785DC8"
# A brighter purple for pressed accent buttons.
ACCENT_DOWN = "#BD76FF"
# Dark text used on gold and purple buttons, so the labels are easy to read.
ACCENT_TEXT = "#2f2a3a"   # dark text used on gold buttons and selections
# Green for the main action buttons (Connect, Send, Join).
GREEN = "#76C77C"
# Darker green used while the mouse hovers over a green button.
GREEN_HOVER = "#4FA952"
# Even darker green used while a green button is pressed.
GREEN_DOWN = "#5DAF67"
# Very dark green text on green buttons.
GREEN_TEXT = "#1F2B22"
# The background of the room that the user is currently in, in the sidebar.
JOINED_ROOM_BG = "#C9A45C"
# Text colour for the joined room: it uses the window background colour, which is dark.
JOINED_ROOM_FG = WIN_BG
# A bright magenta-purple. Used for the selection highlight and the 'Music Lounge' colours.
ROOM_SELECTION_BG = "#D782FF"
# Colours for the two room buttons that are not green. Each entry is (normal, hover, pressed, text).
ROOM_BUTTON_VARIANTS = {
    "purple": (ROOM_SELECTION_BG, ACCENT_HOVER, "#7C61C5", ACCENT_TEXT),
    "yellow": (ACCENT, "#C39D43", "#C89F4E", ACCENT_TEXT),
}
# Background of messages from other people.
OTHER_MESSAGE_BG = "#784572"
# Grey-purple for disabled buttons.
DISABLED = "#6b6179"
# Muted lavender-grey for secondary text that is less important.
DIM_TEXT = "#9d94aa"
# Background of a button when the mouse hovers over it (ghost style).
HOVER_FILL = "#6d6380"
# Background of a button while it is pressed (ghost style).
DOWN_FILL = "#766c8a"
# The font family for all text. Helvetica is common on macOS; Tk falls back on other systems.
FONT = "Helvetica"

# Short description shown in each room's card. The keys must match the room names on the server.
ROOM_INFO = {
    "Gaming Hub": "Video games, esports, gaming news and recommendations.",
    "Music Lounge": "OPM and international artists, songs, playlists and genres.",
    "Book Corner": "Novels, books, manga, manhwa, reading tips and reviews.",
}
# Which picture file to show for each room. The file names are in the images folder.
ROOM_IMAGE_FILES = {
    "Gaming Hub": "gaming.png",
    "Music Lounge": "music.png",
    "Book Corner": "book.png",
}
# Emoji shown in front of each room name.
ROOM_EMOJIS = {
    "Gaming Hub": "🎮",
    "Music Lounge": "🎵",
    "Book Corner": "📚",
}
# Button style for each room's Join button (see ROOM_BUTTON_VARIANTS above).
ROOM_BUTTON_KINDS = {
    "Gaming Hub": "green",
    "Music Lounge": "purple",
    "Book Corner": "yellow",
}
# Colour for each room's title above the chat.
ROOM_TITLE_COLORS = {
    "Gaming Hub": GREEN,
    "Music Lounge": ROOM_SELECTION_BG,
    "Book Corner": ACCENT,
}
# Room card colours: the background, the border and the text.
ROOM_CARD = "#3B3B3F"          # dark grey room cards
ROOM_CARD_BORDER = "#55555A"
ROOM_CARD_TEXT = "#E2DDDD"
# Corner radius of the room cards, in pixels.
ROOM_CARD_RADIUS = 24
