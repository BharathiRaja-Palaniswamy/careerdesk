"""Changes to your profile, as exact steps that code applies.

The chat never changes your profile itself. It proposes edits in this fixed shape;
you see each one described in plain words; nothing is applied until you press
Apply. Then code applies them, and each must hit exactly what it names: a line
is found by a piece of its text, and a piece that matches no line, or several,
is refused with the reason instead of guessing.

What you add through the chat is your own words, so it is a true source, like
your resume. Nothing else adds lines.
"""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

from urllib.parse import urlparse

from .model import TRACK_NAMES, Bullet, Profile, Project, Skill, Track


class EditError(ValueError):
    """An edit that can't be applied, with the reason for you."""


class SetSummary(BaseModel):
    kind: Literal["set_summary"] = "set_summary"
    track: Track
    text: str

    def describe(self) -> str:
        return f"{TRACK_NAMES[self.track]} summary becomes: “{self.text}”"


class SetHeadline(BaseModel):
    kind: Literal["set_headline"] = "set_headline"
    text: str

    def describe(self) -> str:
        return f"Headline becomes: “{self.text}”"


class AddBullet(BaseModel):
    kind: Literal["add_bullet"] = "add_bullet"
    company: str
    text: str
    tracks: list[Track] = Field(default_factory=list)

    def describe(self) -> str:
        return f"Add to {self.company}: “{self.text}”"


class RemoveBullet(BaseModel):
    kind: Literal["remove_bullet"] = "remove_bullet"
    find: str  # a piece of the line's text

    def describe(self) -> str:
        return f"Remove the line containing “{self.find}”"


class RewordBullet(BaseModel):
    kind: Literal["reword_bullet"] = "reword_bullet"
    find: str
    text: str

    def describe(self) -> str:
        return f"Reword the line containing “{self.find}” to: “{self.text}”"


class MoveBullet(BaseModel):
    kind: Literal["move_bullet"] = "move_bullet"
    find: str

    def describe(self) -> str:
        return f"Move the line containing “{self.find}” to the top of its job"


class AddSkill(BaseModel):
    kind: Literal["add_skill"] = "add_skill"
    name: str
    tracks: list[Track] = Field(default_factory=list)

    def describe(self) -> str:
        return f"Add skill: {self.name}"


class RemoveSkill(BaseModel):
    kind: Literal["remove_skill"] = "remove_skill"
    name: str

    def describe(self) -> str:
        return f"Remove skill: {self.name}"


class AddProject(BaseModel):
    """An app or project you built, with what it is and, if it has one, a link to show it."""

    kind: Literal["add_project"] = "add_project"
    name: str = Field(min_length=1, max_length=60)
    about: str = Field(min_length=1, max_length=200)
    link: str = ""

    def describe(self) -> str:
        return f"Add project {self.name}: “{self.about}”" + (f" ({self.link})" if self.link else "")


class SetProjectLink(BaseModel):
    """A project's link: a live demo, a video or its code. Shown on its card and offered in referral notes."""

    kind: Literal["set_project_link"] = "set_project_link"
    name: str
    link: str

    def describe(self) -> str:
        return f"{self.name}'s link becomes {self.link}"


Edit = Annotated[Union[SetSummary, SetHeadline, AddBullet, RemoveBullet, RewordBullet, MoveBullet, AddSkill, RemoveSkill,
                       AddProject, SetProjectLink],
                 Field(discriminator="kind")]


def _link(link: str) -> str:
    """A link must be a full https address (it is shown and shared as it is)."""
    if link and (urlparse(link).scheme != "https" or not urlparse(link).hostname):
        raise EditError(f"A project link must start with https:// (got “{link}”).")
    return link


def _project(profile: Profile, name: str) -> Project:
    found = [p for p in profile.projects if p.name.lower() == name.lower()]
    if not found:
        raise EditError(f"No project named {name}.")
    return found[0]


def _holder(profile: Profile, find: str) -> tuple[list[Bullet], int]:
    """The list holding the one line that contains `find`, and its place in it."""
    found = [(item.bullets, i) for item in [*profile.jobs, *profile.projects]
             for i, b in enumerate(item.bullets) if find.lower() in b.text.lower()]
    if not found:
        raise EditError(f"No line contains “{find}”.")
    if len(found) > 1:
        raise EditError(f"{len(found)} lines contain “{find}”. Use more of the line's words.")
    return found[0]


def _apply_one(profile: Profile, edit) -> None:
    if isinstance(edit, SetSummary):
        profile.summaries[edit.track] = edit.text
    elif isinstance(edit, SetHeadline):
        profile.headline = edit.text
    elif isinstance(edit, AddBullet):
        places = [item for item in [*profile.jobs, *profile.projects]
                  if edit.company.lower() in getattr(item, "company", getattr(item, "name", "")).lower()]
        if len(places) != 1:
            raise EditError(f"Name one job or project for the new line (“{edit.company}” matches {len(places)}).")
        places[0].bullets.append(Bullet(text=edit.text, tracks=edit.tracks))
    elif isinstance(edit, RemoveBullet):
        bullets, i = _holder(profile, edit.find)
        bullets.pop(i)
    elif isinstance(edit, RewordBullet):
        bullets, i = _holder(profile, edit.find)
        bullets[i] = bullets[i].model_copy(update={"text": edit.text})
    elif isinstance(edit, MoveBullet):
        bullets, i = _holder(profile, edit.find)
        bullets.insert(0, bullets.pop(i))
    elif isinstance(edit, AddSkill):
        if any(s.name.lower() == edit.name.lower() for s in profile.skills):
            raise EditError(f"{edit.name} is already a skill.")
        profile.skills.append(Skill(name=edit.name, tracks=edit.tracks))
    elif isinstance(edit, AddProject):
        if any(p.name.lower() == edit.name.lower() for p in profile.projects):
            raise EditError(f"{edit.name} is already a project.")
        profile.projects.append(Project(name=edit.name, about=edit.about, link=_link(edit.link), bullets=[]))
    elif isinstance(edit, SetProjectLink):
        _project(profile, edit.name).link = _link(edit.link)
    elif isinstance(edit, RemoveSkill):
        kept = [s for s in profile.skills if s.name.lower() != edit.name.lower()]
        if len(kept) == len(profile.skills):
            raise EditError(f"{edit.name} is not one of your skills.")
        profile.skills = kept


def apply(profile: Profile, edits: list) -> Profile:
    """A new profile with every edit applied, in order. Your profile is untouched if any edit fails."""
    changed = profile.model_copy(deep=True)
    for edit in edits:
        _apply_one(changed, edit)
    return changed
