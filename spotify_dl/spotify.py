import sys
from spotify_dl.scaffold import log
from spotify_dl.utils import sanitize
from rich.progress import Progress


def _track_song(sp, track_info, position):
    """Build song metadata for a standalone track or a one-based playlist position."""
    album = track_info.get("album") or {}
    images = album.get("images") or []
    artists = track_info.get("artists") or []
    main_artist_id = artists[0].get("uri") if artists else None
    genres = (
        sp.artist(artist_id=main_artist_id).get("genres", [])
        if main_artist_id
        else []
    )
    return {
        "name": track_info.get("name"),
        "artist": ", ".join(artist["name"] for artist in artists),
        "album": album.get("name"),
        "year": (album.get("release_date") or "")[:4],
        "num_tracks": album.get("total_tracks"),
        "num": track_info.get("track_number"),
        "playlist_num": position,
        "cover": images[0]["url"] if images else None,
        "genre": genres[0] if genres else "",
        "spotify_id": track_info.get("id"),
        "track_url": None,
    }


def _playlist_tracks(sp, item_id):
    """Advance the API offset even for unavailable entries and episodes."""
    songs_list = []
    offset = 0
    with Progress() as progress:
        songs_task = progress.add_task(description="Fetching songs from playlist..")
        while True:
            items = sp.playlist_items(
                playlist_id=item_id,
                fields="items,total",
                additional_types=["track"],
                offset=offset,
            )
            total_songs = items.get("total")
            track_info_task = progress.add_task(
                description="Fetching track info", total=len(items["items"])
            )
            for item in items["items"]:
                offset += 1
                track = item.get("item", item.get("track"))
                if not track or track.get("type") == "episode":
                    continue
                song = _track_song(sp, track, offset)
                songs_list.append(song)
                progress.update(
                    task_id=track_info_task,
                    description=f"Fetching track info for \n{song['name']}",
                    advance=1,
                )

            progress.update(
                task_id=songs_task,
                description=f"Fetched {len(songs_list)} of {total_songs} songs from the playlist",
                advance=100,
                total=total_songs,
            )
            if total_songs == offset:
                break

    return songs_list


def fetch_tracks(sp, item_type, item_id):
    """
    Fetches tracks from the provided item_id.
    :param sp: Spotify client
    :param item_type: Type of item being requested for: album/playlist/track
    :param item_id: id of the item
    :return Dictionary of song and artist
    """
    songs_list = []
    offset = 0

    if item_type == "playlist":
        return _playlist_tracks(sp, item_id)

    if item_type == "album":
        with Progress() as progress:
            album_songs_task = progress.add_task(
                description="Fetching songs from the album.."
            )
            while True:
                album_info = sp.album(album_id=item_id)
                items = sp.album_tracks(album_id=item_id, offset=offset)
                total_songs = items.get("total")
                track_album = album_info.get("name")
                track_year = (
                    album_info.get("release_date")[:4]
                    if album_info.get("release_date")
                    else ""
                )
                album_total = album_info.get("total_tracks")
                if len(album_info["images"]) > 0:
                    cover = album_info["images"][0]["url"]
                else:
                    cover = None
                genres = sp.artist(artist_id=album_info["artists"][0]["uri"]).get(
                    "genres", []
                )
                if len(genres) > 0:
                    genre = genres[0]
                else:
                    genre = ""
                for item in items["items"]:
                    track_name = item.get("name")
                    track_artist = ", ".join(
                        [artist["name"] for artist in item["artists"]]
                    )
                    track_num = item["track_number"]
                    spotify_id = item.get("id")
                    songs_list.append(
                        {
                            "name": track_name,
                            "artist": track_artist,
                            "album": track_album,
                            "year": track_year,
                            "num_tracks": album_total,
                            "num": track_num,
                            "track_url": None,
                            "playlist_num": offset + 1,
                            "cover": cover,
                            "genre": genre,
                            "spotify_id": spotify_id,
                        }
                    )
                    offset += 1

                progress.update(
                    task_id=album_songs_task,
                    description=f"Fetched {offset} of {album_total} songs from the album {track_album}",
                    advance=offset,
                    total=album_total,
                )
                if album_total == offset:
                    break

    elif item_type == "track":
        return [_track_song(sp, sp.track(track_id=item_id), 1)]

    return songs_list


def parse_spotify_url(url):
    """
    Parse the provided Spotify playlist URL and determine if it is a playlist, track or album.
    :param url: URL to be parsed

    :return tuple indicating the type and id of the item
    """
    if url.startswith("spotify:"):
        log.error("Spotify URI was provided instead of a playlist/album/track URL.")
        sys.exit(1)
    parsed_url = url.replace("https://open.spotify.com/", "").split("?")[0].split("/")
    index_adjustment = 1 if parsed_url[0].startswith("intl") else 0
    item_type = parsed_url[0+index_adjustment]
    item_id = parsed_url[1+index_adjustment]
    return item_type, item_id


def get_item_name(sp, item_type, item_id):
    """
    Fetch the name of the item.
    :param sp: Spotify Client
    :param item_type: Type of the item
    :param item_id: id of the item
    :return String indicating the name of the item
    """
    if item_type == "playlist":
        name = sp.playlist(playlist_id=item_id, fields="name").get("name")
    elif item_type == "album":
        name = sp.album(album_id=item_id).get("name")
    elif item_type == "track":
        name = sp.track(track_id=item_id).get("name")
    return sanitize(name)


def validate_spotify_urls(urls):
    """
    Validate the URLs and determine if the item types they have are supported
    : return a list of valid urls
    """
    valid_urls = []
    for url in urls:
        item_type, item_id = parse_spotify_url(url)
        log.debug("Got item_type %s and item_id %s", item_type, item_id)
        if item_type not in ["album", "track", "playlist"]:
            log.info("Only albums/tracks/playlists are supported and not %s", item_type)
            continue
        if item_id is None:
            log.info("Couln't get valid item_id for %s", url)
        else:
            valid_urls.append(url)
    return valid_urls
