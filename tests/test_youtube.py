import os
import urllib
import urllib.request
from pathlib import Path
from unittest.mock import MagicMock

from mutagen.easyid3 import EasyID3
from mutagen.id3 import APIC, ID3
from mutagen.mp3 import MP3

from spotify_dl import youtube as yt


def test_download_one_false_skip():

    songs = {
        "urls": [
            {
                "save_path": Path("Hotel California - Live On MTV, 1994"),
                "songs": [
                    {
                        "name": "Hotel California - Live On MTV, 1994",
                        "artist": "Eagles",
                        "album": "Hell Freezes Over (Remaster 2018)",
                        "year": "1994",
                        "num_tracks": 15,
                        "num": 6,
                        "track_url": None,
                        "playlist_num": 1,
                        "cover": "https://i.scdn.co/image/ab67616d0000b27396d28597a5ae44ab66552183",
                        "genre": "album rock",
                        "spotify_id": "2GpBrAoCwt48fxjgjlzMd4",
                    }
                ],
            }
        ]
    }

    yt.download_songs(
        songs=songs,
        output_dir=os.path.dirname(os.path.realpath(__file__)),
        format_string="best",
        skip_mp3=False,
        keep_playlist_order=False,
        no_overwrites=False,
        remove_trailing_tracks=False,
        use_sponsorblock="no",
        file_name_f=yt.default_filename,
        multi_core=0,
    )
    music = MP3(
        "Hotel California - Live On MTV, 1994/Eagles - Hotel California - Live On MTV, 1994.mp3",
        ID3=EasyID3,
    )
    tags = ID3(
        "Hotel California - Live On MTV, 1994/Eagles - Hotel California - Live On MTV, 1994.mp3"
    )
    assert music["artist"][0] == "Eagles"
    assert music["album"][0] == "Hell Freezes Over (Remaster 2018)"
    assert music["genre"][0] == "album rock"
    assert tags.getall("APIC")[0] == APIC(
        encoding=3,
        mime="image/jpeg",
        type=3,
        desc="Cover",
        data=urllib.request.urlopen(songs["urls"][0]["songs"][0].get("cover")).read(),
    )


def test_download_one_true_skip():
    songs = {
        "urls": [
            {
                "save_path": Path("Hotel California - Live On MTV, 1994"),
                "songs": [
                    {
                        "name": "Hotel California - Live On MTV, 1994",
                        "artist": "Eagles",
                        "album": "Hell Freezes Over (Remaster 2018)",
                        "year": "1994",
                        "num_tracks": 15,
                        "num": 6,
                        "track_url": None,
                        "playlist_num": 1,
                        "cover": "https://i.scdn.co/image/ab67616d0000b27396d28597a5ae44ab66552183",
                        "genre": "album rock",
                        "spotify_id": "2GpBrAoCwt48fxjgjlzMd4",
                    }
                ],
            }
        ]
    }
    yt.download_songs(
        songs=songs,
        output_dir=os.path.dirname(os.path.realpath(__file__)),
        format_string="best",
        skip_mp3=True,
        keep_playlist_order=False,
        no_overwrites=False,
        remove_trailing_tracks=False,
        use_sponsorblock="yes",
        file_name_f=yt.default_filename,
        multi_core=0,
    )


def test_download_cover_none():
    songs = {
        "urls": [
            {
                "save_path": Path("The Fairy Feller's Master-Stroke - Remastered 2011"),
                "songs": [
                    {
                        "name": "The Fairy Feller's Master-Stroke - Remastered 2011",
                        "artist": "Queen",
                        "album": "Queen II (Deluxe Edition 2011 Remaster)",
                        "year": "1974",
                        "track_url": None,
                        "num_tracks": 16,
                        "num": 7,
                        "playlist_num": 1,
                        "cover": None,
                        "genre": "classic rock",
                        "spotify_id": "12LhScrlYazmU4vsqpRQNI",
                    }
                ],
            }
        ]
    }
    yt.download_songs(
        songs=songs,
        output_dir=os.path.dirname(os.path.realpath(__file__)),
        format_string="best",
        skip_mp3=False,
        keep_playlist_order=False,
        no_overwrites=False,
        remove_trailing_tracks=False,
        use_sponsorblock="no",
        file_name_f=yt.default_filename,
        multi_core=0,
    )

    music = MP3(
        "The Fairy Feller's Master-Stroke - Remastered 2011/Queen - The Fairy Feller's Master-Stroke - Remastered 2011.mp3",
        ID3=EasyID3,
    )
    tags = ID3(
        "The Fairy Feller's Master-Stroke - Remastered 2011/Queen - The Fairy Feller's Master-Stroke - Remastered 2011.mp3"
    )
    assert music["artist"][0] == "Queen"
    assert music["album"][0] == "Queen II (Deluxe Edition 2011 Remaster)"
    assert music["genre"][0] == "classic rock"
    assert len(tags.getall("APIC")) == 0


class InlineProcess:
    """Runs the target of a multiprocessing.Process in the test process."""

    def __init__(self, target, args):
        self.target = target
        self.args = args

    def start(self):
        self.target(*self.args)

    def join(self):
        pass


def download_offline(monkeypatch, tmp_path, multi_core, skip_mp3):
    # No network: the YouTube clients are replaced, a download makes an empty file.
    extension = "webm" if skip_mp3 else "mp3"

    def fake_ydl(ydl_opts):
        ydl = MagicMock()
        ydl.__enter__.return_value.download.side_effect = lambda _: Path(
            ydl_opts["outtmpl"].replace("%(ext)s", extension)
        ).touch()
        return ydl

    ytmusic = MagicMock()
    ytmusic.__enter__.return_value.search.return_value = [
        {"artists": [{"name": "Artist"}], "title": "Song", "videoId": "id"}
    ]
    monkeypatch.setattr(yt.yt_dlp, "YoutubeDL", fake_ydl)
    monkeypatch.setattr(yt.ytmusicapi, "YTMusic", lambda: ytmusic)
    monkeypatch.setattr(yt.multiprocessing, "Process", InlineProcess)
    monkeypatch.setattr(yt, "set_tags", lambda *args: None)
    monkeypatch.chdir(tmp_path)

    save_path = tmp_path / "Playlist"
    save_path.mkdir()
    (save_path / f"Artist - Old song.{extension}").touch()
    songs = [
        {
            "name": f"Song {num}",
            "artist": "Artist",
            "album": "Album",
            "num": num,
            "track_url": None,
            "playlist_num": num,
        }
        for num in range(1, 5)
    ]
    yt.download_songs(
        songs={"urls": [{"save_path": save_path, "songs": songs}]},
        output_dir=str(tmp_path),
        skip_mp3=skip_mp3,
        no_overwrites=False,
        remove_trailing_tracks="y",
        use_sponsorblock="no",
        file_name_f=yt.default_filename,
        multi_core=multi_core,
    )
    assert sorted(os.listdir(save_path)) == [
        f"Artist - Song {num}.{extension}" for num in range(1, 5)
    ]


def test_remove_trailing_tracks(monkeypatch, tmp_path):
    download_offline(monkeypatch, tmp_path, multi_core=0, skip_mp3=False)


def test_remove_trailing_tracks_multi_core(monkeypatch, tmp_path):
    download_offline(monkeypatch, tmp_path, multi_core=2, skip_mp3=False)


def test_remove_trailing_tracks_skip_mp3(monkeypatch, tmp_path):
    download_offline(monkeypatch, tmp_path, multi_core=0, skip_mp3=True)
