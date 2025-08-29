import discord
from config import Config

DEFAULT_FOOTER = "Maximally : The global hackathon league"


def base_embed(
    title: str,
    description: str | None = None,
    color: discord.Color | None = None
) -> discord.Embed:
    em = discord.Embed(
        title=title,
        description=description or discord.Embed.Empty,
        color=color or discord.Color.blurple()
    )
    if Config.MAXIMALLY_LOGO_URL:
        em.set_thumbnail(url=Config.MAXIMALLY_LOGO_URL)
    em.set_footer(text=DEFAULT_FOOTER)
    return em


def profile_embed(profile: dict) -> discord.Embed:
    em = base_embed(
        f"Profile: {profile['name']}",
        f"Discord: {profile['discord_username']}",
        discord.Color.red()
    )
    if profile.get("skills"):
        em.add_field(name="Skills", value=profile["skills"], inline=False)
    if profile.get("interests"):
        em.add_field(name="Interests", value=profile["interests"], inline=False)
    return em


def search_results_embed(results: list[dict]) -> discord.Embed:
    em = base_embed(
        "🔍 Users Search Results",
        f"Found {len(results)} matching profiles:",
        discord.Color.red()
    )
    if not results:
        em.description = "No matching profiles found."
        return em

    for profile in results:
        skills = profile.get("skills") or "No skills listed"
        interests = profile.get("interests") or "No interests listed"

        em.add_field(
            name=f"{profile['name']} (@{profile['discord_username']})",
            value=f"**Skills:** {skills}\n**Interests:** {interests}\n━━━━━━━━━━━━━━",
            inline=False
        )
    return em


def team_info_embed(team_info: dict) -> discord.Embed:
    owner_name = team_info.get("owner_name", team_info.get("owner", "Unknown"))

    em = base_embed(
        f"Team: {team_info['name']}",
        f"Invite Code: `{team_info['code']}`\nOwner: {owner_name}",
        discord.Color.blue()
    )

    if team_info.get("members"):
        members_list = "\n".join([f"• {member}" for member in team_info["members"]])
        em.add_field(
            name=f"Members ({len(team_info['members'])})",
            value=members_list,
            inline=False
        )
    else:
        em.add_field(
            name="Members",
            value="No members yet",
            inline=False
        )

    return em


__all__ = [
    "base_embed",
    "profile_embed",
    "search_results_embed",
    "team_info_embed",
]
