from app.naming.naming import (
    episode_file_name,
    movie_file_name,
    movie_folder_name,
    season_folder_name,
    show_folder_name,
)
from app.plans.models import Plan, PlanEntry, PlanRequest, TreeNode


def _join(*parts: str) -> str:
    return "/".join(part for part in parts if part)


def _tree(entries: list[PlanEntry]) -> TreeNode:
    root = TreeNode(name="", type="dir")
    for entry in entries:
        parts = entry.rel_path.split("/")
        node = root
        for index, part in enumerate(parts):
            is_last = index == len(parts) - 1
            node_type = entry.type if is_last else "dir"
            child = next((item for item in node.children if item.name == part), None)
            if child is None:
                child = TreeNode(name=part, type=node_type)
                node.children.append(child)
            node = child
    return root


def build_plan(request: PlanRequest) -> Plan:
    options = request.options
    placeholder = str(options.get("placeholder_style", "disc"))
    include_titles = bool(options.get("include_episode_titles", False))
    entries: list[PlanEntry] = []
    subpath = request.dest_subpath.strip("/") if request.dest_subpath else ""
    if subpath:
        entries.append(PlanEntry(rel_path=subpath, type="dir"))

    if request.media_type == "movie":
        folder = movie_folder_name(request.title, request.year, request.provider_ids)
        folder_path = _join(subpath, folder)
        entries.append(PlanEntry(rel_path=folder_path, type="dir"))
        versions = request.movie_versions or [None]
        for version in versions:
            file_name = movie_file_name(
                request.title,
                request.year,
                version=version,
                placeholder=placeholder,
            )
            entries.append(
                PlanEntry(rel_path=_join(folder_path, file_name), type="file")
            )
    else:
        folder = show_folder_name(request.title, request.year, request.provider_ids)
        folder_path = _join(subpath, folder)
        entries.append(PlanEntry(rel_path=folder_path, type="dir"))

        if request.specials_count:
            season_path = _join(folder_path, season_folder_name(0))
            entries.append(PlanEntry(rel_path=season_path, type="dir"))
            for episode in range(1, request.specials_count + 1):
                file_name = episode_file_name(
                    request.title,
                    0,
                    episode,
                    include_episode_title=include_titles,
                    placeholder=placeholder,
                )
                entries.append(
                    PlanEntry(rel_path=_join(season_path, file_name), type="file")
                )

        for season in request.seasons:
            season_path = _join(folder_path, season_folder_name(season.number))
            entries.append(PlanEntry(rel_path=season_path, type="dir"))

            ranges = {
                tuple(range_pair)
                for range_pair in season.multi_episode_ranges
                if len(range_pair) == 2
            }
            covered: set[int] = set()
            for pair in sorted(ranges, key=lambda item: item[0]):
                start, end = pair
                if start < 1 or end < start or end > season.episode_count:
                    continue
                covered.update(range(start, end + 1))
                title = None
                if season.titles and start - 1 < len(season.titles):
                    title = season.titles[start - 1]
                file_name = episode_file_name(
                    request.title,
                    season.number,
                    start,
                    end_episode=end,
                    episode_title=title,
                    include_episode_title=include_titles,
                    placeholder=placeholder,
                )
                entries.append(
                    PlanEntry(rel_path=_join(season_path, file_name), type="file")
                )

            for episode in range(1, season.episode_count + 1):
                if episode in covered:
                    continue
                title = (
                    season.titles[episode - 1]
                    if season.titles and episode - 1 < len(season.titles)
                    else None
                )
                parts = season.split_episodes.get(episode, [])
                if parts:
                    for part in sorted(set(parts)):
                        file_name = episode_file_name(
                            request.title,
                            season.number,
                            episode,
                            part=part,
                            episode_title=title,
                            include_episode_title=include_titles,
                            placeholder=placeholder,
                        )
                        entries.append(
                            PlanEntry(rel_path=_join(season_path, file_name), type="file")
                        )
                else:
                    file_name = episode_file_name(
                        request.title,
                        season.number,
                        episode,
                        episode_title=title,
                        include_episode_title=include_titles,
                        placeholder=placeholder,
                    )
                    entries.append(
                        PlanEntry(rel_path=_join(season_path, file_name), type="file")
                    )

    return Plan(entries=entries, tree=_tree(entries))
