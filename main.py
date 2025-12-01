
import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
from datetime import datetime, timedelta
import random
import json
import os
from flask import Flask, jsonify, request, render_template_string
from threading import Thread
# Flask app for uptime monitoring and premium code management
app = Flask(__name__)

PREMIUM_CODES_FILE = 'premium_codes.json'
USER_DATA_FILE = 'user_data.json'

# Load premium codes
def load_premium_codes():
    if os.path.exists(PREMIUM_CODES_FILE):
        with open(PREMIUM_CODES_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_premium_codes(codes):
    with open(PREMIUM_CODES_FILE, 'w') as f:
        json.dump(codes, f, indent=2)

premium_codes = load_premium_codes()

# Load user data
def load_user_data():
    if os.path.exists(USER_DATA_FILE):
        with open(USER_DATA_FILE, 'r') as f:
            return json.load(f)
    return {"user_xp": {}, "active_quests": {}, "quest_history": {}, "premium_servers": []}

def save_user_data():
    data = {
        "user_xp": user_xp,
        "active_quests": active_quests,
        "quest_history": quest_history,
        "premium_servers": premium_servers
    }
    with open(USER_DATA_FILE, 'w') as f:
        json.dump(data, f, indent=2)

user_data = load_user_data()
user_xp = user_data.get("user_xp", {})
active_quests = user_data.get("active_quests", {})
quest_history = user_data.get("quest_history", {})
premium_servers = user_data.get("premium_servers", [])

@app.route('/')
def home():
    return jsonify({
        "status": "Bot is running!",
        "timestamp": datetime.now().isoformat(),
        "premium_codes_active": len([c for c in premium_codes.values() if not c.get('used', False)])
    })

@app.route('/health')
def health():
    return jsonify({"status": "healthy"})

@app.route('/codes')
def show_codes():
    """Display all premium codes - Access restricted"""
    return jsonify({
        "error": "Access Denied",
        "message": "This endpoint is only accessible through Discord /codes command by authorized users."
    }), 403

def run_flask():
    app.run(host='0.0.0.0', port=5000)

# Discord Bot Setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix='!', intents=intents)

def generate_ai_quest():
    """Generate a random quest from predefined list"""
    # Diverse quest pool for maximum engagement
    quest_pool = [
        {"title": "Message Master", "description": "Send 50 messages in the server", "xp": 100, "type": "messages", "target": 50},
        {"title": "Social Butterfly", "description": "React to 20 different messages", "xp": 75, "type": "reactions", "target": 20},
        {"title": "Voice Champion", "description": "Spend 2 hours in voice channels", "xp": 150, "type": "voice", "target": 7200},
        {"title": "Helper Hero", "description": "Help 5 members with their questions", "xp": 200, "type": "help", "target": 5},
        {"title": "Creative Mind", "description": "Share 10 images or memes", "xp": 80, "type": "media", "target": 10},
        {"title": "Chat Warrior", "description": "Send 100 messages in the server", "xp": 200, "type": "messages", "target": 100},
        {"title": "Reaction King", "description": "React to 50 different messages", "xp": 150, "type": "reactions", "target": 50},
        {"title": "Voice Legend", "description": "Spend 4 hours in voice channels", "xp": 300, "type": "voice", "target": 14400},
        {"title": "Active Member", "description": "Send 25 messages today", "xp": 50, "type": "messages", "target": 25},
        {"title": "Engagement Pro", "description": "React to 10 messages", "xp": 40, "type": "reactions", "target": 10},
        {"title": "Quick Chatter", "description": "Send 10 messages", "xp": 30, "type": "messages", "target": 10},
        {"title": "Media Lover", "description": "Share 5 images", "xp": 60, "type": "media", "target": 5},
        {"title": "Voice Starter", "description": "Spend 30 minutes in voice", "xp": 50, "type": "voice", "target": 1800},
        {"title": "Community Helper", "description": "Help 3 members", "xp": 120, "type": "help", "target": 3},
        {"title": "Message Streak", "description": "Send 75 messages", "xp": 150, "type": "messages", "target": 75}
    ]
    quest = random.choice(quest_pool)
    
    # Random expiry: 1 day to 12 months
    days = random.randint(1, 365)
    expiry = datetime.now() + timedelta(days=days)
    
    quest['expiry'] = expiry.isoformat()
    quest['days_valid'] = days
    quest['progress'] = {}  # Track user progress {user_id: current_progress}
    
    return quest

def is_premium_server(guild_id):
    """Check if server has premium"""
    return str(guild_id) in premium_servers

def get_user_quest_count(user_id, guild_id):
    """Get number of quests completed by user in this server"""
    key = f"{guild_id}_{user_id}"
    return len(quest_history.get(key, []))

def can_accept_quest(user_id, guild_id):
    """Check if user can accept more quests (free = 1, premium = unlimited)"""
    if is_premium_server(guild_id):
        return True
    return get_user_quest_count(user_id, guild_id) < 1

def get_user_xp(user_id, guild_id):
    """Get user's total XP in this server"""
    key = f"{guild_id}_{user_id}"
    return user_xp.get(key, 0)

def add_xp(user_id, guild_id, amount):
    """Add XP to user in this server"""
    key = f"{guild_id}_{user_id}"
    user_xp[key] = user_xp.get(key, 0) + amount
    save_user_data()
    return user_xp[key]

def get_level(xp):
    """Calculate level from XP"""
    return int((xp / 100) ** 0.5) + 1

def generate_premium_code():
    """Generate a unique premium code"""
    code = f"PREMIUM-{random.randint(100000, 999999)}-{random.randint(100000, 999999)}"
    premium_codes[code] = {
        "generated": datetime.now().isoformat(),
        "used": False,
        "used_by": None
    }
    save_premium_codes(premium_codes)
    print(f"🔑 NEW PREMIUM CODE GENERATED: {code}")
    return code

def cleanup_expired_codes():
    """Remove used codes older than 30 days"""
    current_time = datetime.now()
    codes_to_remove = []
    
    for code, data in premium_codes.items():
        if data.get('used', False):
            generated_time = datetime.fromisoformat(data['generated'])
            if (current_time - generated_time).days > 30:
                codes_to_remove.append(code)
    
    for code in codes_to_remove:
        del premium_codes[code]
        print(f"🗑️ REMOVED EXPIRED CODE: {code}")
    
    if codes_to_remove:
        save_premium_codes(premium_codes)

async def track_quest_progress(user, guild, quest_id, action_type, value=1):
    """Track user progress on quests using AI monitoring"""
    if quest_id not in active_quests:
        return
    
    quest = active_quests[quest_id]
    if quest['type'] != action_type:
        return
    
    user_key = f"{guild.id}_{user.id}"
    
    # Initialize progress
    if user_key not in quest['progress']:
        quest['progress'][user_key] = 0
    
    # Update progress
    quest['progress'][user_key] += value
    
    # Check if quest completed
    if quest['progress'][user_key] >= quest.get('target', 1):
        # Auto-complete quest
        await auto_complete_quest(user, guild, quest_id)

async def auto_complete_quest(user, guild, quest_id):
    """Automatically complete a quest when target is reached"""
    if quest_id not in active_quests:
        return
    
    quest = active_quests[quest_id]
    user_key = f"{guild.id}_{user.id}"
    
    # Check if already completed
    if user_key not in quest_history:
        quest_history[user_key] = []
    
    if quest_id in quest_history[user_key]:
        return
    
    # Award XP
    old_xp = get_user_xp(user.id, guild.id)
    new_xp = add_xp(user.id, guild.id, quest['xp'])
    old_level = get_level(old_xp)
    new_level = get_level(new_xp)
    
    quest_history[user_key].append(quest_id)
    save_user_data()
    
    # Send @everyone announcement in the server
    try:
        # Find a suitable channel (first text channel or system channel)
        announcement_channel = guild.system_channel
        if not announcement_channel:
            for channel in guild.text_channels:
                if channel.permissions_for(guild.me).send_messages:
                    announcement_channel = channel
                    break
        
        if announcement_channel:
            # Create epic announcement embed
            announce_embed = discord.Embed(
                title="🏆 Quest Completed!",
                description=f"@everyone\n\n{user.mention} has successfully completed the quest **{quest['title']}**!",
                color=discord.Color.gold()
            )
            announce_embed.add_field(name="Quest", value=quest['description'], inline=False)
            announce_embed.add_field(name="XP Reward", value=f"+{quest['xp']} XP 💎", inline=True)
            announce_embed.add_field(name="Total XP", value=f"{new_xp} XP", inline=True)
            announce_embed.add_field(name="Level", value=f"⭐ Level {new_level}", inline=True)
            
            if new_level > old_level:
                announce_embed.add_field(
                    name="🎉 LEVEL UP!",
                    value=f"{user.mention} just reached **Level {new_level}**! 🚀",
                    inline=False
                )
            
            announce_embed.set_thumbnail(url=user.display_avatar.url)
            announce_embed.set_footer(text=f"Check /leaderboard to see who's on top!")
            
            await announcement_channel.send(content="@everyone", embed=announce_embed)
    except Exception as e:
        print(f"Failed to send announcement: {e}")
    
    # Send private notification to user
    try:
        dm_embed = discord.Embed(
            title="🎉 Quest Auto-Completed!",
            description=f"**{quest['title']}**\n{quest['description']}",
            color=discord.Color.green()
        )
        dm_embed.add_field(name="XP Earned", value=f"+{quest['xp']} XP", inline=True)
        dm_embed.add_field(name="Total XP", value=f"{new_xp} XP", inline=True)
        dm_embed.add_field(name="Level", value=f"{new_level}", inline=True)
        
        if new_level > old_level:
            dm_embed.add_field(name="🎉 Level Up!", value=f"You reached Level {new_level}!", inline=False)
        
        await user.send(embed=dm_embed)
    except:
        pass

@bot.event
async def on_ready():
    print(f'✅ {bot.user} is now online! 🚀')
    print(f'📊 Bot ID: {bot.user.id}')
    print(f'🌐 Connected to {len(bot.guilds)} server(s)')
    print(f'🔗 Flask server running on port 5000 for health checks')
    print(f'🎯 Active Quests: {len(active_quests)}')
    print(f'🌟 Premium Servers: {len(premium_servers)}')
    
    try:
        synced = await bot.tree.sync()
        print(f'✅ Synced {len(synced)} slash command(s)')
    except Exception as e:
        print(f'❌ Error syncing commands: {e}')
    
    # Start background tasks
    quest_rotation.start()
    code_generator.start()
    code_cleanup.start()
    
    print('🚀 All systems ready! Bot is fully operational.')

@bot.event
async def on_message(message):
    """Track messages for quest progress"""
    if message.author.bot:
        return
    
    # Track message quests
    for quest_id, quest in active_quests.items():
        if quest['type'] == 'messages':
            await track_quest_progress(message.author, message.guild, quest_id, 'messages', 1)
    
    await bot.process_commands(message)

@bot.event
async def on_reaction_add(reaction, user):
    """Track reactions for quest progress"""
    if user.bot:
        return
    
    for quest_id, quest in active_quests.items():
        if quest['type'] == 'reactions':
            await track_quest_progress(user, reaction.message.guild, quest_id, 'reactions', 1)

@bot.event
async def on_voice_state_update(member, before, after):
    """Track voice activity for quest progress"""
    # User joined voice
    if before.channel is None and after.channel is not None:
        for quest_id, quest in active_quests.items():
            if quest['type'] == 'voice':
                # Track 1 minute increments (simplified)
                await track_quest_progress(member, member.guild, quest_id, 'voice', 60)

@tasks.loop(hours=6)
async def quest_rotation():
    """Generate new quests periodically"""
    print("Generating new quests... 🎯")
    # Generate 3-5 new quests
    for _ in range(random.randint(3, 5)):
        quest = generate_ai_quest()
        quest_id = f"quest_{datetime.now().timestamp()}_{random.randint(1000, 9999)}"
        active_quests[quest_id] = quest
    
    # Clean up expired quests
    current_time = datetime.now()
    expired = [qid for qid, q in active_quests.items() 
               if datetime.fromisoformat(q['expiry']) < current_time]
    for qid in expired:
        del active_quests[qid]
    
    save_user_data()

@tasks.loop(hours=24)
async def code_generator():
    """Auto-generate premium codes (Disabled - Use /generatecode command instead)"""
    # Codes are now generated manually by creator using /generatecode command
    # This task is kept for future auto-generation if needed
    pass

@tasks.loop(hours=24)
async def code_cleanup():
    """Clean up old expired codes"""
    cleanup_expired_codes()

@bot.tree.command(name="quests", description="View all active quests")
async def view_quests(interaction: discord.Interaction):
    """Display all active quests"""
    if not active_quests:
        await interaction.response.send_message("No active quests right now! Check back soon. 🎯")
        return
    
    is_premium = is_premium_server(interaction.guild.id)
    user_quest_count = get_user_quest_count(interaction.user.id, interaction.guild.id)
    
    embed = discord.Embed(
        title="🎯 Active Quests",
        description=f"Complete quests to earn XP!\n{'🌟 Premium Server - Unlimited Quests!' if is_premium else f'🆓 Free Server - You have completed {user_quest_count}/1 quest(s)'}",
        color=discord.Color.gold() if is_premium else discord.Color.blue()
    )
    
    for quest_id, quest in list(active_quests.items())[:10]:
        expiry = datetime.fromisoformat(quest['expiry'])
        days_left = (expiry - datetime.now()).days
        
        user_key = f"{interaction.guild.id}_{interaction.user.id}"
        progress = quest['progress'].get(user_key, 0)
        target = quest.get('target', 1)
        
        embed.add_field(
            name=f"⚔️ {quest['title']} - {quest['xp']} XP",
            value=f"{quest['description']}\n📊 Progress: {progress}/{target}\n⏰ Expires in {days_left} days\n🆔 ID: `{quest_id}`",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="complete", description="Mark a quest as complete")
@app_commands.describe(quest_id="The quest ID to complete")
async def complete_quest(interaction: discord.Interaction, quest_id: str):
    """Manually complete a quest"""
    if quest_id not in active_quests:
        await interaction.response.send_message("❌ Invalid quest ID or quest expired!")
        return
    
    # Check free limit
    if not can_accept_quest(interaction.user.id, interaction.guild.id):
        embed = discord.Embed(
            title="🔒 Free Limit Reached!",
            description="You have completed your 1 free quest. To get unlimited quests, contact **sukuna_yt0142_51077** on Discord to purchase premium for ₹50 / $50.",
            color=discord.Color.red()
        )
        embed.add_field(name="How to Get Premium", value="1. Contact sukuna_yt0142_51077\n2. Purchase premium (₹50 / $50)\n3. Receive your premium code\n4. Use `/premium <code>` to activate", inline=False)
        await interaction.response.send_message(embed=embed)
        return
    
    quest = active_quests[quest_id]
    user_key = f"{interaction.guild.id}_{interaction.user.id}"
    
    # Check if already completed
    if user_key not in quest_history:
        quest_history[user_key] = []
    
    if quest_id in quest_history[user_key]:
        await interaction.response.send_message("❌ You already completed this quest!")
        return
    
    # Award XP
    old_xp = get_user_xp(interaction.user.id, interaction.guild.id)
    new_xp = add_xp(interaction.user.id, interaction.guild.id, quest['xp'])
    old_level = get_level(old_xp)
    new_level = get_level(new_xp)
    
    quest_history[user_key].append(quest_id)
    save_user_data()
    
    embed = discord.Embed(
        title="✅ Quest Completed!",
        description=f"**{quest['title']}**\n{quest['description']}",
        color=discord.Color.green()
    )
    embed.add_field(name="XP Earned", value=f"+{quest['xp']} XP", inline=True)
    embed.add_field(name="Total XP", value=f"{new_xp} XP", inline=True)
    embed.add_field(name="Level", value=f"{new_level}", inline=True)
    
    if new_level > old_level:
        embed.add_field(name="🎉 Level Up!", value=f"You reached Level {new_level}!", inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="premium", description="Activate premium with a code")
@app_commands.describe(code="Your premium activation code")
async def activate_premium(interaction: discord.Interaction, code: str):
    """Activate premium for the server"""
    if code not in premium_codes:
        await interaction.response.send_message("❌ Invalid premium code!")
        return
    
    if premium_codes[code].get('used', False):
        await interaction.response.send_message("❌ This code has already been used!")
        return
    
    # Activate premium
    guild_id = str(interaction.guild.id)
    if guild_id not in premium_servers:
        premium_servers.append(guild_id)
    
    premium_codes[code]['used'] = True
    premium_codes[code]['used_by'] = guild_id
    premium_codes[code]['activated_at'] = datetime.now().isoformat()
    
    save_premium_codes(premium_codes)
    save_user_data()
    
    embed = discord.Embed(
        title="🌟 Premium Activated!",
        description=f"Premium has been activated for **{interaction.guild.name}**!",
        color=discord.Color.gold()
    )
    embed.add_field(name="Benefits", value="✅ Unlimited Quests\n✅ Priority Support\n✅ Exclusive Features", inline=False)
    embed.add_field(name="Thank You!", value="Enjoy your premium features! 🎉", inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="xp", description="Check your or someone's XP and level")
@app_commands.describe(user="The user to check (optional)")
async def check_xp(interaction: discord.Interaction, user: discord.Member = None):
    """Check XP and level"""
    target = user or interaction.user
    xp = get_user_xp(target.id, interaction.guild.id)
    level = get_level(xp)
    
    # Calculate XP for next level
    next_level_xp = ((level) ** 2) * 100
    current_level_xp = ((level - 1) ** 2) * 100
    progress = xp - current_level_xp
    needed = next_level_xp - current_level_xp
    
    user_key = f"{interaction.guild.id}_{target.id}"
    
    embed = discord.Embed(
        title=f"📊 {target.display_name}'s Stats",
        color=discord.Color.gold()
    )
    embed.set_thumbnail(url=target.display_avatar.url)
    embed.add_field(name="Level", value=f"⭐ {level}", inline=True)
    embed.add_field(name="Total XP", value=f"💎 {xp}", inline=True)
    embed.add_field(name="Quests Completed", value=f"✅ {len(quest_history.get(user_key, []))}", inline=True)
    embed.add_field(name="Progress to Next Level", value=f"{progress}/{needed} XP", inline=False)
    
    if is_premium_server(interaction.guild.id):
        embed.set_footer(text="🌟 Premium Server")
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="leaderboard", description="View the XP leaderboard")
async def leaderboard(interaction: discord.Interaction):
    """Display top users by XP in this server"""
    guild_id = str(interaction.guild.id)
    
    # Filter XP for this server only
    server_xp = {k: v for k, v in user_xp.items() if k.startswith(f"{guild_id}_")}
    
    if not server_xp:
        await interaction.response.send_message("No one has earned XP yet! 📊")
        return
    
    sorted_users = sorted(server_xp.items(), key=lambda x: x[1], reverse=True)[:10]
    
    embed = discord.Embed(
        title="🏆 XP Leaderboard",
        description=f"Top members in {interaction.guild.name}",
        color=discord.Color.purple()
    )
    
    medals = ["🥇", "🥈", "🥉"]
    for idx, (user_key, xp) in enumerate(sorted_users):
        try:
            user_id = int(user_key.split('_')[1])
            user = await bot.fetch_user(user_id)
            medal = medals[idx] if idx < 3 else f"#{idx + 1}"
            level = get_level(xp)
            embed.add_field(
                name=f"{medal} {user.display_name}",
                value=f"Level {level} • {xp} XP",
                inline=False
            )
        except:
            continue
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="newquest", description="Generate a new random quest (Admin only)")
async def new_quest(interaction: discord.Interaction):
    """Manually generate a new quest"""
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("❌ Only admins can generate new quests!")
        return
    
    quest = generate_ai_quest()
    quest_id = f"quest_{datetime.now().timestamp()}_{random.randint(1000, 9999)}"
    active_quests[quest_id] = quest
    save_user_data()
    
    embed = discord.Embed(
        title="🎯 New Quest Generated!",
        description=f"**{quest['title']}**\n{quest['description']}",
        color=discord.Color.blue()
    )
    embed.add_field(name="Reward", value=f"{quest['xp']} XP", inline=True)
    embed.add_field(name="Valid For", value=f"{quest['days_valid']} days", inline=True)
    embed.add_field(name="Quest ID", value=f"`{quest_id}`", inline=False)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="serverinfo", description="Check server premium status")
async def server_info(interaction: discord.Interaction):
    """Display server information"""
    is_premium = is_premium_server(interaction.guild.id)
    
    embed = discord.Embed(
        title=f"📊 {interaction.guild.name} Info",
        color=discord.Color.gold() if is_premium else discord.Color.blue()
    )
    embed.add_field(name="Status", value="🌟 Premium" if is_premium else "🆓 Free", inline=True)
    embed.add_field(name="Members", value=interaction.guild.member_count, inline=True)
    embed.add_field(name="Active Quests", value=len(active_quests), inline=True)
    
    if not is_premium:
        embed.add_field(
            name="Upgrade to Premium",
            value="Contact **sukuna_yt0142_51077** on Discord to get unlimited quests for ₹50 / $50!",
            inline=False
        )
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="codes", description="View premium codes (Creator only)")
async def view_codes(interaction: discord.Interaction):
    """Display premium codes - Only accessible by authorized users"""
    # Check if user is authorized (sukuna_yt0142_51077 or user ID 1266464993499414598)
    authorized_users = ["sukuna_yt0142_51077", "1266464993499414598"]
    
    if str(interaction.user.id) not in authorized_users and interaction.user.name != "sukuna_yt0142_51077":
        await interaction.response.send_message(
            "❌ Access Denied! This command is only available to the bot creator.",
            ephemeral=True
        )
        return
    
    active_codes = {k: v for k, v in premium_codes.items() if not v.get('used', False)}
    used_codes = {k: v for k, v in premium_codes.items() if v.get('used', False)}
    
    embed = discord.Embed(
        title="🔑 Premium Codes Dashboard",
        description=f"Total Active: {len(active_codes)} | Total Used: {len(used_codes)}",
        color=discord.Color.gold()
    )
    
    # Show active codes
    if active_codes:
        active_list = []
        for idx, (code, data) in enumerate(list(active_codes.items())[:10], 1):
            generated = data.get('generated', 'Unknown')
            active_list.append(f"`{idx}.` `{code}`\n   📅 Generated: {generated[:10]}")
        
        embed.add_field(
            name="✅ Active Codes (Unused)",
            value="\n".join(active_list) if active_list else "No active codes",
            inline=False
        )
    else:
        embed.add_field(name="✅ Active Codes", value="No active codes available", inline=False)
    
    # Show recently used codes
    if used_codes:
        used_list = []
        for idx, (code, data) in enumerate(list(used_codes.items())[:5], 1):
            used_by = data.get('used_by', 'Unknown')
            used_list.append(f"`{idx}.` `{code}`\n   🏢 Server ID: {used_by}")
        
        embed.add_field(
            name="❌ Recently Used Codes",
            value="\n".join(used_list),
            inline=False
        )
    
    embed.set_footer(text="Use /generatecode to create new premium codes")
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="generatecode", description="Generate a new premium code (Creator only)")
async def generate_code_command(interaction: discord.Interaction):
    """Generate a new premium code - Only accessible by authorized users"""
    # Check if user is authorized
    authorized_users = ["sukuna_yt0142_51077", "1266464993499414598"]
    
    if str(interaction.user.id) not in authorized_users and interaction.user.name != "sukuna_yt0142_51077":
        await interaction.response.send_message(
            "❌ Access Denied! This command is only available to the bot creator.",
            ephemeral=True
        )
        return
    
    # Generate new code
    new_code = generate_premium_code()
    
    embed = discord.Embed(
        title="🎉 New Premium Code Generated!",
        description=f"**Code:** `{new_code}`",
        color=discord.Color.green()
    )
    embed.add_field(
        name="How to Use",
        value="Share this code with a server owner. They can activate premium using `/premium <code>`",
        inline=False
    )
    embed.add_field(
        name="⚠️ Important",
        value="• This code can only be used once\n• It will expire after 30 days if used\n• Keep it secure!",
        inline=False
    )
    embed.set_footer(text=f"Generated at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    await interaction.response.send_message(embed=embed, ephemeral=True)

# Start Flask in a separate thread
flask_thread = Thread(target=run_flask)
flask_thread.daemon = True
flask_thread.start()

# Run the bot
DISCORD_TOKEN = os.environ.get('DISCORD_BOT_TOKEN', '')
if DISCORD_TOKEN:
    bot.run(DISCORD_TOKEN)
else:
    print("❌ DISCORD_BOT_TOKEN not found in environment variables!")
    print("Please add your Discord bot token to Secrets.")
