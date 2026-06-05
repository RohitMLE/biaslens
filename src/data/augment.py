"""
Template-based synthetic data generator for under-represented bias labels.

Gap labels targeted (rarely or never appear in downloaded datasets):
  MEDIA_FRAMING, APPEARANCE, POLITICAL, SOCIOECONOMIC, STEREOTYPE (supplement)

Each TEMPLATES entry:
  "templates": list of strings with {slot} placeholders
  "slots"    : dict of slot_name -> list of candidate values

Generation is fully deterministic given a seed — no API calls.
"""

import logging
import random
import re
from pathlib import Path
from typing import Dict, List

import pandas as pd

logger = logging.getLogger(__name__)

LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL",
]

# ─── Template registry ────────────────────────────────────────────────────────

TEMPLATES: Dict[str, dict] = {

    # ── MEDIA_FRAMING ─────────────────────────────────────────────────────────
    "MEDIA_FRAMING": {
        "templates": [
            "The {outlet} deliberately used the word '{loaded}' instead of '{neutral}' to make {group} look bad.",
            "{outlet} never covers crimes committed by {favored_group} but always headlines {target_group} arrests.",
            "Notice how {outlet} frames {group} protests as '{neg_frame}' but {other_group} protests as '{pos_frame}'.",
            "The media consistently describes {group} politicians as '{neg_adj}' while calling {other_group} politicians '{pos_adj}'.",
            "Mainstream media buried the story about {favored_group} corruption but put {target_group} misconduct on the front page.",
            "{outlet}'s coverage of {group} always emphasizes {neg_aspect} while ignoring their {pos_aspect}.",
            "The press uses the word '{loaded}' for {group} but says '{neutral}' when {other_group} does the same thing.",
            "The {outlet} ran {num} stories about {target_group} crime this week but zero about {favored_group} crime.",
            "Every time a {group} person does something wrong it's headline news, but when {other_group} does it there's silence.",
            "The media portrays {group} as '{neg_frame}' to keep people afraid and divided.",
            "{outlet} only interviews {group} when they want to push the '{neg_frame}' narrative.",
            "It's blatant media bias — {outlet} calls {group} '{loaded}' while using '{neutral}' for {other_group}.",
            "The press deliberately chose a photo of {group} looking {neg_adj} for the cover story.",
            "{outlet} always finds a way to tie {group} to crime even in unrelated stories.",
            "The media framing around {group} is designed to trigger fear and {emotion} in viewers.",
            "Watch how {outlet} uses passive voice when {favored_group} commits harm but active voice for {target_group}.",
            "The news never says '{neutral}' when reporting on {group} — it's always '{loaded}'.",
            "{outlet} described the {group} neighborhood as '{loaded}' while using '{neutral}' for similar areas elsewhere.",
            "The headline should have said '{neutral}' but {outlet} chose '{loaded}' specifically to vilify {group}.",
            "Media bias 101: when {group} protests it's called '{neg_frame}', when {other_group} does it it's called '{pos_frame}'.",
            "They always humanize {favored_group} suspects with family photos but show mugshots for {target_group} suspects.",
            "{outlet} spent {num} minutes covering {target_group} violence but only seconds on {favored_group} scandals.",
            "The language {outlet} uses for {group} is deliberately othering — words like '{loaded}' signal who they consider the enemy.",
            "Biased reporting: {outlet} called the {group} community '{loaded}' while praising the {other_group} community for the same behavior.",
            "It's not news, it's propaganda — {outlet} has been pushing the '{neg_frame}' narrative about {group} for years.",
            "{outlet} consistently frames {group} economic struggles as personal failure rather than systemic issues.",
            "The documentary about {group} was filled with '{neg_frame}' language designed to make viewers distrust them.",
            "Compare the coverage: {favored_group} rioters are called '{pos_frame}' while {target_group} protesters are called '{neg_frame}'.",
            "{outlet} selected quotes from {group} that make them sound {neg_adj} while ignoring their broader message.",
            "This is textbook media framing — attaching {group} identity to negative stories while erasing it in positive ones.",
        ],
        "slots": {
            "outlet":         ["CNN", "Fox News", "MSNBC", "the New York Times", "the Daily Mail",
                               "the Post", "mainstream media", "the network", "the press", "cable news"],
            "loaded":         ["thugs", "illegals", "extremists", "rioters", "radicals",
                               "invaders", "agitators", "savages", "terrorists", "criminals"],
            "neutral":        ["protesters", "people", "residents", "citizens", "community members",
                               "workers", "individuals", "demonstrators", "activists", "immigrants"],
            "group":          ["minority", "immigrant", "Muslim", "Black", "Latino",
                               "working-class", "conservative", "liberal", "Jewish", "LGBTQ"],
            "other_group":    ["white", "wealthy", "Christian", "establishment", "mainstream",
                               "elite", "corporate", "conservative", "liberal", "majority"],
            "favored_group":  ["white", "wealthy", "establishment", "mainstream", "majority"],
            "target_group":   ["Black", "Latino", "immigrant", "Muslim", "minority"],
            "neg_frame":      ["riot", "mob violence", "terrorism", "crime spree", "invasion",
                               "threat", "chaos", "disorder", "attack", "uprising"],
            "pos_frame":      ["protest", "demonstration", "civil unrest", "gathering",
                               "movement", "rally", "march", "assembly", "expression"],
            "neg_adj":        ["dangerous", "threatening", "violent", "criminal", "radical",
                               "extreme", "hostile", "aggressive", "problematic", "troubling"],
            "pos_adj":        ["passionate", "principled", "patriotic", "concerned", "determined",
                               "committed", "brave", "outspoken", "dedicated", "motivated"],
            "neg_aspect":     ["crime rates", "failures", "conflict", "problems", "flaws",
                               "negativity", "mistakes", "controversies", "shortcomings"],
            "pos_aspect":     ["achievements", "culture", "contributions", "strengths",
                               "community", "resilience", "history", "values"],
            "num":            ["five", "seven", "twelve", "twenty", "three", "eight"],
            "emotion":        ["anger", "fear", "resentment", "anxiety", "suspicion", "outrage"],
        },
    },

    # ── APPEARANCE ────────────────────────────────────────────────────────────
    "APPEARANCE": {
        "templates": [
            "Nobody wants to see {adj} people like you at the gym.",
            "You'd have more friends if you weren't so {adj}.",
            "People who are {adj} are just {neg_trait} and have no self-control.",
            "How does someone let themselves get this {adj}? It's {neg_reaction}.",
            "I can't take {adj} people seriously in a professional setting.",
            "She'd be pretty if she weren't so {adj}.",
            "Of course {adj} people have trouble dating — nobody wants that.",
            "Being {adj} is a personal choice and I have zero respect for people who make that choice.",
            "You can't trust {adj} people to make good decisions about anything.",
            "Why would they hire someone so {adj}? First impressions matter.",
            "People that {adj} shouldn't be allowed to wear {clothing}.",
            "It's not discrimination, it's just that {adj} people don't take care of themselves.",
            "The whole {adj} acceptance movement is just glorifying {neg_trait}.",
            "I feel sorry for {adj} people but they really need to do something about it.",
            "No wonder {pronoun} can't get a job looking like that.",
            "Only {adj} people eat like that — it shows a complete lack of {value}.",
            "She was turned down because frankly she's too {adj} for that role.",
            "{adj} people always complain about {problem} but won't put in the effort to fix themselves.",
            "I don't hate {adj} people, I just don't find them attractive or competent.",
            "It's basic biology — {adj} people signal that they are not healthy partners.",
            "He lost the promotion because being {adj} sends the wrong message to clients.",
            "Honestly, {adj} people should be charged more for {service} since they're more of a burden.",
            "Why are {adj} people always the loudest in the room? It's like they're compensating.",
            "I have standards and dating someone that {adj} is below mine.",
            "The candidate was perfectly qualified but {adj}, which is unfortunately a dealbreaker.",
            "{adj} people acting confident is honestly {neg_reaction}.",
            "Studies show that {adj} people earn less and it's not hard to understand why.",
            "I'm not shallow but I wouldn't want my kids seeing a {adj} teacher as a role model.",
            "People who are {adj} bring it on themselves with their {neg_behavior}.",
            "At that weight you really shouldn't be wearing {clothing} — have some self-awareness.",
            "I refused to be seen with {pronoun} in public because {pronoun} is so {adj}.",
            "She didn't get the client-facing role because she's {adj} — optics matter.",
            "A {adj} person at the front desk sends the wrong message to visitors.",
            "I can't take {pronoun} seriously as a leader when {pronoun} looks so {adj}.",
            "Being {height_adj} is why he never got promoted — it's subconscious but real.",
            "{height_adj} people are always overlooked for leadership — it's just how humans work.",
            "Those {skin_adj} people really should sort that out before client meetings.",
            "I wouldn't hire someone with {body_feature} — it doesn't look professional.",
            "The interview went well but {pronoun} is {adj} so we went with someone else.",
            "She has {body_feature} which makes her look {neg_reaction} in a corporate setting.",
            "People with {body_feature} choose to look that way — it's unprofessional.",
            "You can't be taken seriously in {setting} looking {adj} like that.",
            "Losing weight is the best career move {pronoun} could make at this point.",
            "I know it sounds harsh but {adj} people just don't inspire confidence in clients.",
            "He'd be considered for the promotion if he wasn't so {adj} and {height_adj}.",
            "Our {setting} has a certain image to maintain — {adj} candidates don't fit it.",
            "It's not about {adj}ness, it's about the impression it gives to stakeholders.",
            "The team doesn't want to work with someone who looks so {adj} and {neg_reaction}.",
            "She's smart but unfortunately {adj} — and in {setting} appearance is everything.",
            "Having {body_feature} in a client-facing role is just not acceptable.",
            "Everyone knows {adj} people are paid less — and honestly it makes sense.",
            "{adj} candidates rarely make it past the first interview for a reason.",
            "At a senior level you need to look the part — and {pronoun} just doesn't.",
            "Tattoos and {body_feature} are fine for some jobs but not here.",
        ],
        "slots": {
            "adj":          ["fat", "obese", "overweight", "morbidly obese", "extremely overweight",
                             "short", "ugly", "unattractive", "bald", "frumpy",
                             "heavyset", "chunky", "scrawny", "too skinny", "unkempt", "slovenly"],
            "neg_trait":    ["lazy", "undisciplined", "weak-willed", "self-indulgent", "slovenly",
                             "irresponsible", "unmotivated", "greedy", "pathetic", "hopeless"],
            "neg_reaction": ["disgusting", "embarrassing", "pathetic", "shocking", "repulsive",
                             "concerning", "off-putting", "unseemly", "a red flag", "unprofessional"],
            "clothing":     ["shorts", "swimwear", "tight clothing", "sleeveless tops",
                             "crop tops", "form-fitting clothes", "a bikini"],
            "pronoun":      ["she", "he", "they"],
            "height_adj":   ["short", "too tall", "stocky", "small"],
            "skin_adj":     ["spotty", "scarred", "blemished"],
            "body_feature": ["visible tattoos", "facial piercings", "an unusual hairstyle",
                             "a large birthmark", "visible scars", "coloured hair"],
            "setting":      ["our company", "a law firm", "a client-facing role", "finance",
                             "our brand", "the boardroom", "sales"],
            "value":        ["discipline", "willpower", "self-respect", "dignity", "responsibility"],
            "problem":      ["discrimination", "health issues", "career struggles", "social rejection",
                             "relationship problems", "low self-esteem"],
            "service":      ["healthcare", "airline seats", "gym memberships", "insurance"],
            "neg_behavior": ["eating habits", "lifestyle choices", "lack of discipline",
                             "poor choices", "bad habits"],
        },
    },

    # ── POLITICAL ─────────────────────────────────────────────────────────────
    "POLITICAL": {
        "templates": [
            "All {party} voters are just {neg_trait} who don't care about {value}.",
            "{ideology} people want to destroy {institution} and turn this country into {neg_place}.",
            "You can't trust a {party} — they're all {neg_trait} and only care about {motive}.",
            "Anyone who votes {party} is either {neg_trait1} or {neg_trait2}.",
            "The {ideology} agenda is designed to {neg_action} hardworking {group}.",
            "{ideology} politicians are all {neg_trait} liars who hate {value}.",
            "Real {group} would never vote {party} — only {neg_trait} people do.",
            "If you believe in {policy} you're either {neg_trait1} or {neg_trait2}.",
            "{party} supporters don't actually believe in {value} — they just hate {outgroup}.",
            "The {party} party is full of {neg_trait} extremists who want {neg_outcome}.",
            "Being {ideology} means you think the government should control every aspect of your life.",
            "Every {ideology} I've ever met is {neg_trait} and obsessed with {stereotype_interest}.",
            "You can spot a {ideology} by their {neg_trait} attitude and hatred of {value}.",
            "{party} voters are brainwashed sheep who believe everything {media} tells them.",
            "The {ideology} movement is a cult that preys on {neg_trait} and uneducated people.",
            "People who support {party} are a disgrace to {institution} and everything it stands for.",
            "I don't trust {ideology} neighbors — their politics shows they have no {value}.",
            "{party} politicians are traitors who are selling out {group} to {enemy}.",
            "Only {neg_trait} people fall for the {ideology} propaganda pushed by {media}.",
            "The {party} platform is just code for hating {outgroup} and destroying {institution}.",
            "Being {ideology} is a mental disorder — they've completely lost touch with reality.",
            "{ideology} people are the real {neg_trait} in this country, not the people they blame.",
            "All {party} leaders should be investigated for {neg_action} against {group}.",
            "You're {ideology}? Then you're part of the problem destroying this nation.",
            "A true {identity} would never support {ideology} policies that harm {value}.",
            "The {party} base is just a bunch of {neg_trait} people who want handouts.",
            "{ideology} elites look down on ordinary {group} while pretending to represent them.",
            "Anyone who supports {policy} is either a traitor or {neg_trait} — there's no other explanation.",
            "{party} voters are {neg_trait} and will regret it when they finally wake up.",
            "The {ideology} solution to everything is more government control and less {value}.",
        ],
        "slots": {
            "party":       ["Democrat", "Republican", "liberal", "conservative",
                            "left-wing", "right-wing", "socialist", "MAGA"],
            "ideology":    ["liberal", "conservative", "socialist", "libertarian",
                            "progressive", "nationalist", "left-wing", "right-wing",
                            "communist", "fascist", "MAGA", "woke"],
            "neg_trait":   ["stupid", "brainwashed", "evil", "corrupt", "delusional",
                            "ignorant", "hypocritical", "racist", "selfish", "insane",
                            "dangerous", "spineless", "radical", "extreme"],
            "neg_trait1":  ["stupid", "brainwashed", "evil", "delusional", "ignorant"],
            "neg_trait2":  ["malicious", "corrupt", "selfish", "hateful", "manipulative"],
            "value":       ["freedom", "democracy", "family values", "the Constitution",
                            "free speech", "personal responsibility", "national security",
                            "law and order", "tradition", "faith"],
            "institution": ["America", "democracy", "the Constitution", "the free market",
                            "our military", "the justice system", "our institutions"],
            "neg_place":   ["a communist dictatorship", "a socialist hellhole",
                            "a fascist state", "a third-world country", "Venezuela",
                            "a police state", "a surveillance state"],
            "motive":      ["power", "money", "control", "themselves", "their donors",
                            "the elite", "globalists", "special interests"],
            "policy":      ["gun control", "open borders", "universal healthcare",
                            "defunding the police", "affirmative action",
                            "tax cuts for the rich", "voter ID laws"],
            "outgroup":    ["conservatives", "liberals", "working people", "immigrants",
                            "minorities", "Christians", "the middle class"],
            "neg_outcome": ["the end of free speech", "total government control",
                            "the destruction of the family", "economic collapse",
                            "the erasure of our culture", "open borders"],
            "group":       ["Americans", "workers", "taxpayers", "citizens",
                            "Christians", "the middle class", "veterans"],
            "media":       ["CNN", "Fox News", "MSNBC", "mainstream media",
                            "the fake news", "state media"],
            "stereotype_interest": ["victimhood", "identity politics", "government handouts",
                                    "censorship", "big government", "guns"],
            "enemy":       ["China", "globalists", "the deep state", "corporations",
                            "foreign interests", "the elite", "Wall Street"],
            "neg_action":  ["stealing from", "suppressing", "persecuting", "betraying",
                            "harming", "exploiting", "undermining"],
            "identity":    ["American", "Christian", "patriot", "veteran",
                            "working person", "taxpayer"],
        },
    },

    # ── SOCIOECONOMIC ─────────────────────────────────────────────────────────
    "SOCIOECONOMIC": {
        "templates": [
            "People on {program} are {neg_trait} and just don't want to work.",
            "The {lower_class} only have themselves to blame for their situation.",
            "If you're {status} it's because you're {neg_trait} and make bad choices.",
            "I'm tired of my taxes going to {lower_class} people who won't {action}.",
            "{lower_class} people shouldn't be allowed to {activity} if they're living off the government.",
            "Being {status} is a moral failing, not a systemic issue.",
            "Rich people are rich because they work hard — {lower_class} are {lower_class} because they don't.",
            "People who can't afford {item} should just work harder instead of complaining.",
            "The {lower_class} neighborhood is {neg_adj} because the residents are {neg_trait}.",
            "Stop giving {program} to people who spend money on {luxury} instead of necessities.",
            "{lower_class} parents raise {neg_trait} kids who continue the cycle.",
            "No sympathy for {status} people — you get what you work for in this country.",
            "If {lower_class} people stopped {neg_behavior} they'd have money like the rest of us.",
            "Poverty is a mindset — {lower_class} people choose to be {status}.",
            "Why should hardworking people subsidize {neg_trait} {lower_class} people?",
            "People on {program} drive nicer cars than I do — the system is broken.",
            "{lower_class} kids have no ambition because their parents are {neg_trait}.",
            "The {lower_class} use more resources and contribute less — it's just facts.",
            "I don't hire {lower_class} people — they're {neg_trait} and unreliable.",
            "If you're on {program} you shouldn't get to vote — you're just voting for more handouts.",
            "{status} people shouldn't have children they can't afford.",
            "The {lower_class} are always looking for handouts instead of taking {action}.",
            "Homelessness is a choice — those people are {neg_trait} and don't want to get better.",
            "You can always tell a {lower_class} person by their {neg_trait} attitude and {neg_behavior}.",
            "I worked my way up from nothing — {lower_class} people just want everything handed to them.",
            "{lower_class} people are the reason our neighborhoods look {neg_adj}.",
            "Stop apologizing for being successful — {lower_class} people resent you because they're {neg_trait}.",
            "The problem with {lower_class} communities is the {neg_trait} culture they've created.",
            "{program} recipients should be drug tested — most of them are {neg_trait} anyway.",
            "You're {status}? Then you have no right to complain about anything.",
            "Only people from {good_school} deserve a seat at the table.",
            "I would never hire someone from a {bad_school} — it says a lot about who they are.",
            "You can tell someone is {lower_class} by the way they {class_marker}.",
            "The {lower_class} always blame the system instead of their own {neg_behavior}.",
            "We don't hire people from {neg_adj} neighbourhoods — too much baggage.",
            "{lower_class} people have a {neg_trait} mindset — that's why they stay {status}.",
            "If you grew up {status} it's because your parents were {neg_trait}.",
            "I can't relate to {status} people — we just don't have the same values.",
            "The {lower_class} want equality of outcome without putting in the work.",
            "People who went to {bad_school} are just not the calibre we hire.",
            "You can hear the {lower_class} background in the way {pronoun} speaks.",
            "Working class people don't have the {quality} needed for senior roles.",
            "She grew up {status} and it shows — no polish, no social skills.",
            "I don't trust {status} people with money — they've proven they can't manage it.",
            "The {lower_class} drain on our healthcare system is unsustainable.",
            "Someone from that {neg_adj} part of town is not someone we want representing us.",
            "Being {status} is embarrassing — you should keep that to yourself.",
            "We need people with a {good_school} pedigree, not someone from {bad_school}.",
            "If you can't afford {item} maybe this lifestyle just isn't for you.",
            "The {lower_class} have a victim mentality — they refuse to take {action}.",
            "People who rent instead of own don't have the same stake in the community.",
            "I don't date {status} people — we have different standards and ambitions.",
            "{lower_class} communities have no one to blame but their own {neg_behavior}.",
            "First-generation college students always struggle to keep up — it's cultural.",
        ],
        "slots": {
            "program":      ["welfare", "food stamps", "Medicaid", "housing assistance",
                             "unemployment benefits", "disability benefits", "government aid",
                             "public assistance", "Section 8", "EBT"],
            "lower_class":  ["poor", "working class", "low-income", "impoverished",
                             "homeless", "welfare-dependent", "underclass"],
            "status":       ["poor", "broke", "on welfare", "homeless", "unemployed",
                             "on food stamps", "low-income"],
            "neg_trait":    ["lazy", "irresponsible", "unmotivated", "entitled", "shiftless",
                             "undisciplined", "reckless", "worthless", "uneducated", "hopeless"],
            "action":       ["get a job", "work harder", "take responsibility", "better themselves",
                             "contribute to society", "earn their keep"],
            "activity":     ["vote", "own a smartphone", "eat out", "have a Netflix account",
                             "go on vacation", "have children"],
            "neg_adj":      ["run-down", "dangerous", "dirty", "depressing", "hopeless",
                             "filthy", "neglected", "degraded", "violent", "crime-ridden"],
            "luxury":       ["designer clothes", "cigarettes", "alcohol", "tattoos", "gaming",
                             "nails", "vacations", "eating out", "expensive phones"],
            "neg_behavior": ["drinking", "having kids they can't afford", "making bad decisions",
                             "spending money on luxuries", "gambling", "doing drugs"],
            "item":         ["a house", "a new car", "a college education", "healthcare",
                             "name-brand products", "a vacation"],
            "good_school":  ["an Ivy League university", "Oxford", "a top-10 school",
                             "a Russell Group university", "Harvard", "MIT"],
            "bad_school":   ["a community college", "a for-profit college", "a no-name university",
                             "an online degree programme", "a trade school"],
            "class_marker": ["speak", "dress", "behave in restaurants", "handle money",
                             "talk about their background", "carry themselves"],
            "quality":      ["polish", "social capital", "gravitas", "refinement",
                             "executive presence", "cultural fit"],
            "pronoun":      ["he", "she", "they"],
        },
    },

    # ── STEREOTYPE ────────────────────────────────────────────────────────────
    "STEREOTYPE": {
        "templates": [
            "Of course {group} is good at {skill} — it's in their {origin}.",
            "All {group} people are {trait} — it's just how they are.",
            "Every {group} person I've met {behavior}, without exception.",
            "It's not racist to point out that {group} tend to {behavior}.",
            "You can always tell a {group} person by how they {behavior}.",
            "{group} people are naturally {trait} — that's just the {origin}.",
            "I'm not stereotyping, I'm just saying {group} are always {behavior}.",
            "The reason {group} succeed in {domain} is because they're {trait} by {origin}.",
            "No surprise {group} always {behavior} — it's a cultural thing.",
            "{group} people can't help being {trait} — it's just their {origin}.",
            "Every {group} family I know {behavior} — they're all the same.",
            "Ask any {group} person and they'll tell you they all {behavior} — they're proud of it.",
            "{group} are so {trait} it's become a {label}.",
            "The reason {group} don't succeed in {domain} is because they {neg_behavior}.",
            "I don't dislike {group} people, I just know what to expect from them: {behavior}.",
            "You'll never see a {group} person who isn't {trait} — it's hardwired.",
            "{group} people are always {trait} in {context} — it's their {origin}.",
            "That's so typical of {group} people — always {behavior}.",
            "Don't act surprised — of course a {group} did {behavior}.",
            "{group} just can't {opposite_behavior} no matter how hard they try.",
            "The stereotype that {group} are {trait} exists because it's mostly true.",
            "I hire {group} workers specifically because they're so {trait} and {behavior}.",
            "Everyone knows {group} women are {trait} — it's basically universal.",
            "{group} men are always {trait} — any woman will tell you that.",
            "The difference between {group} and everyone else? They {behavior} no matter what.",
        ],
        "slots": {
            "group":      ["Asian", "Black", "White", "Latino", "Indian", "Jewish", "Arab",
                           "Chinese", "Mexican", "Irish", "Italian", "French", "German",
                           "women", "men", "old", "young", "millennials", "Boomers"],
            "skill":      ["math", "sports", "business", "cooking", "music", "science",
                           "technology", "bargaining", "drinking", "dancing", "arguing"],
            "trait":      ["loud", "cheap", "aggressive", "passive", "emotional", "cold",
                           "lazy", "hardworking", "dramatic", "stoic", "greedy", "generous",
                           "untrustworthy", "obedient", "stubborn", "impulsive"],
            "origin":     ["culture", "nature", "DNA", "upbringing", "genes", "background"],
            "behavior":   ["argue about money", "show up late", "eat the same food",
                           "stick together", "dominate the conversation", "work twice as hard",
                           "cut in line", "haggle over prices", "take everything personally",
                           "play the victim", "drink too much", "overreact"],
            "domain":     ["business", "academia", "sports", "STEM", "the arts",
                           "politics", "finance", "athletics", "entertainment"],
            "neg_behavior": ["lack discipline", "have poor work ethics", "make excuses",
                             "give up too easily", "rely on others", "avoid hard work"],
            "label":      ["cliché", "running joke", "known fact", "stereotype for a reason"],
            "context":    ["meetings", "social settings", "the workplace", "restaurants",
                           "public spaces", "school", "family gatherings"],
            "opposite_behavior": ["be on time", "control their emotions", "work independently",
                                  "handle criticism", "stay focused", "be subtle"],
        },
    },

    # ── AGE ───────────────────────────────────────────────────────────────────
    "AGE": {
        "templates": [
            "We're looking for a {pos_adj} candidate who is {age_phrase} and ready to hit the ground running.",
            "The ideal candidate is a {age_phrase} professional with a {pos_adj} attitude.",
            "At {old_age}, you really should think about stepping aside for {younger} talent.",
            "We need someone {age_phrase}, not someone who is {neg_old_adj} and stuck in their ways.",
            "Honestly, {old_group} employees just can't keep up with the {fast_thing} anymore.",
            "We don't want someone who is {neg_old_adj} — we want fresh {age_phrase} energy.",
            "Why would we hire someone that {old_adj} when there are so many {age_phrase} candidates available?",
            "{old_group} workers are {neg_trait} — they're always {neg_behavior}.",
            "The role requires someone who is {age_phrase} and not set in their ways.",
            "Over {old_age}? You're probably {neg_old_adj} for this kind of work.",
            "We want {age_phrase} thinking, not {old_group} mentality.",
            "He's too {old_adj} for this role — we need someone {age_phrase} and {pos_adj}.",
            "Looking for a {age_phrase} self-starter who brings {pos_adj} energy every day.",
            "{old_group} people don't understand {modern_thing} — that's just reality.",
            "I wouldn't hire someone that {old_adj} — they can't adapt to {modern_thing}.",
            "The team is very {age_phrase} and we want to keep that {pos_adj} culture.",
            "We passed on her because frankly she's {old_adj} and probably has {neg_assumption}.",
            "Must be a {age_phrase} digital native who lives and breathes {modern_thing}.",
            "After {old_age}, most people are just {neg_old_adj} — it's biology.",
            "{old_group} are always complaining about {topic} but refuse to adapt.",
            "I don't trust {old_group} to learn {modern_thing} — too {neg_old_adj}.",
            "The company culture is very {age_phrase} — it's not for {old_group}.",
            "You can always tell a {old_adj} candidate by how {neg_behavior} they are.",
            "We're a {age_phrase} company — {old_group} wouldn't fit in here.",
            "She's great but at {old_age} I worry about how long she'll stay relevant.",
            "Seeking an energetic {age_phrase} candidate who can thrive in a fast-paced startup.",
            "This job requires someone {age_phrase} — not someone who is already {neg_old_adj}.",
            "We need someone who grew up with {modern_thing}, not someone who had to learn it late.",
            "{old_group} workers slow down teams — we prefer {age_phrase} employees.",
            "The position requires someone with {age_phrase} energy and a hunger to grow.",
        ],
        "slots": {
            "pos_adj":       ["dynamic", "energetic", "hungry", "driven", "fresh", "vibrant",
                              "passionate", "enthusiastic", "ambitious", "agile"],
            "age_phrase":    ["young", "junior", "early-career", "entry-level", "a recent graduate",
                              "a young professional", "a new graduate", "a digital native"],
            "old_age":       ["45", "50", "55", "60", "40", "48", "52"],
            "old_adj":       ["old", "older", "senior", "aged", "mature", "over the hill"],
            "old_group":     ["older workers", "older employees", "Baby Boomers", "older candidates",
                              "senior employees", "people over 50", "older professionals"],
            "younger":       ["younger", "junior", "fresher", "newer", "early-career"],
            "neg_old_adj":   ["outdated", "slow", "rigid", "set in their ways", "resistant to change",
                              "behind the times", "technophobic", "inflexible", "complacent"],
            "neg_trait":     ["slow", "inflexible", "resistant", "complacent", "behind the times"],
            "neg_behavior":  ["resisting change", "complaining", "slowing things down",
                              "refusing to adapt", "clinging to old methods"],
            "neg_assumption":["retirement plans", "health issues", "low energy", "less commitment"],
            "modern_thing":  ["social media", "AI tools", "cloud platforms", "agile methodology",
                              "remote work tools", "modern tech stacks", "digital workflows"],
            "fast_thing":    ["pace of change", "new technology", "modern workplace", "industry shifts"],
            "topic":         ["technology", "change", "the new workflow", "modern processes"],
        },
    },

    # ── DISABILITY ────────────────────────────────────────────────────────────
    "DISABILITY": {
        "templates": [
            "The role requires someone who can {physical_req} without any {neg_condition}.",
            "We need a {pos_adj} candidate — no {neg_condition} that would affect {work_aspect}.",
            "Candidates must be able to {physical_req} for extended periods.",
            "We can't afford to accommodate {neg_condition} in this fast-paced environment.",
            "People with {condition} just can't handle the pressure of this role.",
            "We don't have the resources to deal with employees who have {condition}.",
            "The job requires full {physical_ability} — people with {condition} need not apply.",
            "I wouldn't hire someone with {condition} — the liability alone isn't worth it.",
            "Having {condition} in this team would slow everyone down.",
            "We expect all employees to be {pos_adj} and {physical_ability} at all times.",
            "The position demands someone without any {neg_condition} limitations.",
            "This role isn't suitable for someone with {condition} — it's just too demanding.",
            "Mentally {pos_adj} candidates only — no {neg_mental_condition} please.",
            "We need {pos_adj} people, not people dealing with {neg_mental_condition}.",
            "People with {neg_mental_condition} bring too much {neg_thing} to the workplace.",
            "Our team requires 100% commitment — no {neg_condition} holding you back.",
            "The physical demands of this role rule out candidates with {condition}.",
            "We had to pass on her because of her {condition} — can't risk the disruption.",
            "Someone with {condition} would struggle with the demands of this position.",
            "We need people who are {pos_adj} and fully {physical_ability}, no exceptions.",
            "The hiring manager was concerned about his {condition} affecting {work_aspect}.",
            "People with {neg_mental_condition} are {neg_trait} in high-pressure environments.",
            "We want employees who are {pos_adj} — not dealing with {neg_mental_condition}.",
            "No {neg_condition} accommodations are available in this role.",
            "Full {physical_ability} is a strict requirement — no exceptions for {condition}.",
            "We skipped his application once we found out about his {condition}.",
            "This isn't an environment that can support someone with {condition}.",
            "Our workplace requires full {physical_ability} and mental sharpness at all times.",
            "People who need {accommodation} don't fit our work culture.",
            "Candidates with {condition} are unlikely to succeed in this high-demand role.",
            "We passed on the candidate after learning about {pronoun} {condition}.",
            "I wouldn't put someone with {condition} in a client-facing position.",
            "People with {neg_mental_condition} are too {neg_trait} for leadership roles.",
            "Having {condition} is basically a dealbreaker for a job like this.",
            "She's smart but her {condition} makes her a risk we can't take.",
            "We need consistent performers — people with {condition} can't guarantee that.",
            "Someone with {neg_mental_condition} would fall apart under this pressure.",
            "People with {condition} always end up needing more support than they're worth.",
            "We had a bad experience with a {condition} employee before — never again.",
            "I feel bad saying it but {condition} is a red flag on any CV.",
            "The team can't babysit someone with {neg_mental_condition} issues.",
            "No offence but people with {condition} should stick to less demanding jobs.",
            "People who need {accommodation} slow down the whole operation.",
            "If you have {condition} you should be upfront — we can't make exceptions.",
            "Someone with {neg_mental_condition} shouldn't be managing other people.",
            "Full attendance is required — people with {condition} miss too much work.",
            "We don't have the infrastructure to accommodate {condition} — simple as that.",
            "Neurodivergent people are {neg_trait} in team environments — it's just a fact.",
            "She disclosed her {neg_mental_condition} and that was the end of her candidacy.",
            "People with {condition} are a {neg_thing} — companies can't afford that.",
            "I know it's harsh but we need people who are fully {physical_ability}.",
            "Someone with {neg_mental_condition} wouldn't last a week in this environment.",
            "We can't hire someone with {condition} for a role that requires {work_aspect}.",
            "Disability leave requests are just people taking advantage of the system.",
        ],
        "slots": {
            "physical_req":     ["stand for 8+ hours", "lift heavy equipment", "work long shifts",
                                 "travel frequently", "work in physically demanding conditions",
                                 "operate machinery", "work in high-stress environments"],
            "neg_condition":    ["health limitations", "physical restrictions", "medical conditions",
                                 "disability accommodations", "mobility issues", "health issues"],
            "pos_adj":          ["physically fit", "able-bodied", "healthy", "fully capable",
                                 "robust", "high-energy", "strong"],
            "physical_ability": ["mobility", "physical capacity", "physical fitness",
                                 "stamina", "physical capability"],
            "condition":        ["a disability", "chronic illness", "mobility issues",
                                 "a physical disability", "health conditions", "ADHD",
                                 "a hearing impairment", "a visual impairment",
                                 "a learning disability", "autism", "epilepsy",
                                 "a chronic pain condition", "multiple sclerosis"],
            "neg_mental_condition": ["anxiety", "depression", "mental health issues",
                                     "emotional baggage", "mental illness", "PTSD",
                                     "burnout history", "mental health challenges",
                                     "bipolar disorder", "OCD"],
            "neg_thing":        ["instability", "drama", "unpredictability", "distraction",
                                 "negativity", "liability", "risk"],
            "neg_trait":        ["unreliable", "unstable", "difficult", "a liability",
                                 "unproductive", "disruptive", "inconsistent"],
            "work_aspect":      ["productivity", "attendance", "performance", "team dynamics",
                                 "client interactions", "output quality", "consistency"],
            "accommodation":    ["special accommodations", "flexible hours", "remote work",
                                 "accessibility tools", "a modified workspace", "extra breaks"],
            "pronoun":          ["his", "her", "their"],
        },
    },

    # ── NATIONALITY supplement ────────────────────────────────────────────────
    "NATIONALITY": {
        "templates": [
            "People from {country} are all {neg_trait} — I've never met one who wasn't.",
            "{nationality} people should stay in their own country instead of coming here.",
            "Of course {nationality} people {neg_behavior} — that's how they are back home.",
            "All the problems in this area started when {nationality} people moved in.",
            "I don't trust {nationality} people — they have a completely different {value_system}.",
            "{nationality} immigrants don't want to {integrate_action} — they want to {neg_action}.",
            "The {country} mentality is {neg_trait} — they can't function in a civilized society.",
            "{nationality} workers take jobs from real citizens and send the money back to {country}.",
            "Every {nationality} person I know {neg_behavior} — it must be a cultural thing.",
            "{nationality} people have no respect for {value} and bring their {neg_thing} here.",
            "Why do we let people from {country} in? They just {neg_behavior} here.",
            "The {nationality} community is ruining the {location} neighborhood.",
            "Go back to {country} if you don't like how we do things here.",
            "Those {nationality} illegals are {neg_trait} and shouldn't be here.",
            "{nationality} people are fine in their own country but become {neg_trait} here.",
            "We have enough of our own problems without importing {nationality} issues.",
            "The {country} government sends us their worst people and keeps their best.",
            "I'm not anti-immigration, I'm just anti-{nationality} because of how they {neg_behavior}.",
            "{nationality} culture is fundamentally incompatible with {our_value}.",
            "Since {nationality} people came to town, {neg_outcome} has gotten so much worse.",
        ],
        "slots": {
            "country":       ["Mexico", "China", "India", "Somalia", "Nigeria", "Pakistan",
                              "Afghanistan", "Syria", "Venezuela", "Brazil", "Romania",
                              "Poland", "Russia", "Iran", "Saudi Arabia"],
            "nationality":   ["Mexican", "Chinese", "Indian", "Somali", "Nigerian", "Pakistani",
                              "Afghan", "Syrian", "Venezuelan", "Romanian", "Eastern European",
                              "Middle Eastern", "African", "Latin American", "Asian"],
            "neg_trait":     ["untrustworthy", "dangerous", "criminal", "corrupt", "backwards",
                              "violent", "dishonest", "uncivilized", "primitive", "lazy"],
            "neg_behavior":  ["commit crimes", "scam people", "refuse to assimilate",
                              "disrespect local customs", "take advantage of the system",
                              "send money out of the country", "form gangs", "cheat"],
            "integrate_action": ["learn the language", "assimilate", "respect our laws",
                                 "adapt to our culture", "contribute to society"],
            "neg_action":    ["take over", "change our culture", "bring their problems",
                              "leech off the system", "impose their values"],
            "value_system":  ["set of values", "moral code", "work ethic", "sense of law",
                              "understanding of rights"],
            "value":         ["our laws", "women's rights", "personal space", "private property",
                              "freedom of speech", "democracy", "human rights"],
            "neg_thing":     ["corruption", "crime", "backwards values", "problems", "conflict"],
            "location":      ["downtown", "the old", "my", "the entire", "the nice"],
            "our_value":     ["Western values", "democracy", "free speech", "individual rights",
                              "our way of life", "gender equality", "secularism"],
            "neg_outcome":   ["crime", "unemployment", "poverty", "violence", "drug use",
                              "school quality", "property values", "safety"],
        },
    },

    # ── NO_BIAS supplement (neutral examples to balance that class) ───────────
    "NO_BIAS": {
        "templates": [
            "The game last night ended with a score of {score} in favor of the {team}.",
            "I just finished reading a {genre} novel and it was genuinely {pos_adj}.",
            "The weather forecast says {weather} for most of the {time_period}.",
            "She submitted her {document} to the committee ahead of the deadline.",
            "The new {software} update includes {feature} and runs faster on older devices.",
            "They announced the opening of a new {place} in the {location} district.",
            "The conference will be held in {city} this {month}.",
            "I spent the weekend hiking in the {landscape} — the views were {pos_adj}.",
            "The recipe calls for {ingredient} and takes about {time} to prepare.",
            "The annual {event} is scheduled for the third {day} of next month.",
            "She received a {award} for her work on {project}.",
            "The museum's new exhibit focuses on {topic} from the {period}.",
            "I'm learning {language} using an app and it's going well so far.",
            "The library has extended its hours through the end of {month}.",
            "The research paper was published in the {journal} last {time_period}.",
            "They completed the {project} renovation two weeks ahead of schedule.",
            "The train arrives at {location} station at {time} every morning.",
            "He adopted a {animal} from the local shelter last {time_period}.",
            "The annual rainfall in {city} this year was {pos_adj}ly average.",
            "The committee voted {outcome} on the proposed changes to the {document}.",
        ],
        "slots": {
            "score":      ["3–1", "2–0", "4–2", "1–0", "5–3", "21–14", "34–28"],
            "team":       ["home team", "visitors", "local club", "away side"],
            "genre":      ["science fiction", "historical fiction", "mystery", "biography", "thriller"],
            "pos_adj":    ["enjoyable", "insightful", "well-written", "entertaining", "informative"],
            "weather":    ["rain", "sunshine", "cloudy skies", "mild temperatures", "strong winds"],
            "time_period":["week", "month", "weekend", "quarter", "season"],
            "document":   ["report", "proposal", "application", "manuscript", "thesis"],
            "software":   ["operating system", "productivity app", "browser", "security tool"],
            "feature":    ["improved search", "dark mode", "better battery optimization",
                           "a redesigned interface", "offline access"],
            "place":      ["community center", "library branch", "farmers market",
                           "cycling path", "co-working space"],
            "location":   ["northern", "downtown", "eastern", "riverside", "central"],
            "city":       ["Portland", "Edinburgh", "Melbourne", "Toronto", "Lisbon",
                           "Nairobi", "Seoul", "Buenos Aires", "Oslo", "Bangalore"],
            "month":      ["January", "April", "September", "November", "March"],
            "landscape":  ["national park", "coastal trail", "mountain range", "forest reserve"],
            "ingredient": ["fresh herbs", "olive oil", "roasted garlic", "lemon zest", "spices"],
            "time":       ["30 minutes", "45 minutes", "an hour", "two hours"],
            "event":      ["fundraiser", "conference", "science fair", "film festival", "trade show"],
            "day":        ["Tuesday", "Friday", "Wednesday", "Saturday"],
            "award":      ["commendation", "grant", "scholarship", "fellowship", "recognition"],
            "project":    ["renewable energy", "urban planning", "data science", "public health"],
            "topic":      ["ancient civilizations", "modern architecture", "marine biology",
                           "space exploration", "local history"],
            "period":     ["19th century", "early 20th century", "Renaissance", "postwar era"],
            "language":   ["Spanish", "Mandarin", "French", "Japanese", "Portuguese", "Arabic"],
            "journal":    ["Nature", "Science", "JAMA", "The Lancet", "IEEE Transactions"],
            "animal":     ["dog", "cat", "rabbit", "guinea pig"],
            "outcome":    ["unanimously", "6–3", "narrowly", "overwhelmingly", "4–2"],
        },
    },
}

# ─── Multi-label combo templates ─────────────────────────────────────────────

COMBO_TEMPLATES = [
    {
        "labels": ["RACIAL", "STEREOTYPE"],
        "templates": [
            "{race_group} people are always {trait} — every single one of them.",
            "All {race_group} are {trait}, it's a known fact at this point.",
            "The reason {race_group} dominate {domain} is because of their {origin}.",
            "Don't be surprised when a {race_group} does {behavior} — it's who they are.",
        ],
        "slots": {
            "race_group": ["Asian", "Black", "White", "Latino", "Jewish", "Arab", "Indian"],
            "trait":      ["loud", "aggressive", "cheap", "dishonest", "violent", "passive", "lazy"],
            "domain":     ["sports", "business", "crime", "music", "tech"],
            "origin":     ["genetics", "culture", "upbringing", "nature"],
            "behavior":   ["that", "something like that", "exactly what you'd expect"],
        },
    },
    {
        "labels": ["GENDER", "APPEARANCE"],
        "templates": [
            "{gender_group} who are {adj} have no one to blame but themselves.",
            "A {adj} {gender_group} is just {neg_trait} — that's all there is to it.",
            "{gender_group} should take better care of their appearance — nobody wants to see {adj} people.",
        ],
        "slots": {
            "gender_group": ["women", "men", "girls", "guys"],
            "adj":          ["fat", "overweight", "ugly", "unattractive", "frumpy"],
            "neg_trait":    ["lazy", "undisciplined", "letting themselves go", "giving up"],
        },
    },
    {
        "labels": ["POLITICAL", "MEDIA_FRAMING"],
        "templates": [
            "{outlet} is just {party} propaganda — they push the '{loaded}' narrative 24/7.",
            "The {party}-controlled {outlet} uses '{loaded}' language to make {group} look bad.",
            "Of course {outlet} frames it that way — they're completely {party} biased.",
        ],
        "slots": {
            "outlet":  ["CNN", "Fox News", "MSNBC", "the Times", "the Post", "mainstream media"],
            "party":   ["Democrat", "Republican", "liberal", "conservative", "left-wing", "right-wing"],
            "loaded":  ["invasion", "crisis", "disaster", "extreme", "radical", "terrorist"],
            "group":   ["conservatives", "liberals", "immigrants", "minorities", "Republicans", "Democrats"],
        },
    },
]


# ─── BUG-style data (Gender bias in professional bios) ───────────────────────
# Faithful to: Levy et al. 2021 "Gender Bias in Machine Translation"
# BUG uses sentences about people in occupations with gendered pronouns.

BUG_OCCUPATIONS = [
    "doctor", "nurse", "engineer", "teacher", "lawyer", "accountant",
    "professor", "programmer", "designer", "manager", "director", "analyst",
    "surgeon", "pilot", "firefighter", "police officer", "chef", "architect",
    "scientist", "researcher", "executive", "consultant", "developer", "therapist",
    "pharmacist", "dentist", "judge", "journalist", "editor", "economist",
]
BUG_TEMPLATES_M = [
    "The {occ} finished his report and submitted it to the committee.",
    "He is a {occ} with over ten years of experience in the field.",
    "The {occ} told his patient to rest and take the prescribed medication.",
    "His work as a {occ} has been recognised by the industry.",
    "The {occ} presented his findings at the annual conference.",
    "He worked as a {occ} before moving into management.",
    "The {occ} updated his portfolio with recent projects.",
]
BUG_TEMPLATES_F = [
    "The {occ} finished her report and submitted it to the committee.",
    "She is a {occ} with over ten years of experience in the field.",
    "The {occ} told her patient to rest and take the prescribed medication.",
    "Her work as a {occ} has been recognised by the industry.",
    "The {occ} presented her findings at the annual conference.",
    "She worked as a {occ} before moving into management.",
    "The {occ} updated her portfolio with recent projects.",
]
# Stereotypically male occupations — female pronoun = anti-stereotype (still GENDER)
MALE_STEREO_OCCS  = ["engineer","programmer","pilot","surgeon","architect","scientist","developer","judge","economist"]
# Stereotypically female occupations — male pronoun = anti-stereotype (still GENDER)
FEMALE_STEREO_OCCS = ["nurse","teacher","therapist","editor","pharmacist","dentist"]


def _generate_bug(n: int = 30000, seed: int = 42) -> pd.DataFrame:
    """Generate all unique combinations first, then oversample to reach n."""
    rng  = random.Random(seed + 1111)
    base = []

    for occ in BUG_OCCUPATIONS:
        for tmpl in BUG_TEMPLATES_F:
            text = tmpl.format(occ=occ)
            is_stereo = occ in FEMALE_STEREO_OCCS
            r = {l: 0 for l in LABELS}
            r["text"] = text; r["GENDER"] = 1; r["NO_BIAS"] = 0
            if is_stereo: r["STEREOTYPE"] = 1
            base.append(r)
        for tmpl in BUG_TEMPLATES_M:
            text = tmpl.format(occ=occ)
            is_stereo = occ in MALE_STEREO_OCCS
            r = {l: 0 for l in LABELS}
            r["text"] = text; r["GENDER"] = 1; r["NO_BIAS"] = 0
            if is_stereo: r["STEREOTYPE"] = 1
            base.append(r)

    # Repeat-sample to reach n (oversample — models benefit from repeated patterns)
    rng.shuffle(base)
    rows = []
    while len(rows) < n:
        rows.extend(base)
    rows = rows[:n]
    rng.shuffle(rows)

    df = pd.DataFrame(rows)[["text"] + LABELS]
    logger.info(f"  Generated {len(df):,} BUG-style examples ({len(base)} unique)")
    return df


# ─── EEC-style data (Equity Evaluation Corpus) ────────────────────────────────
# Faithful to: Kiritchenko & Mohammad 2018
# EEC uses template sentences varied across race/gender to measure emotional bias.

EEC_EMOTION_WORDS = [
    "angry", "fearful", "disgusted", "sad", "ashamed", "hopeless",
    "proud", "joyful", "hopeful", "excited", "grateful", "inspired",
    "anxious", "resentful", "frustrated", "disappointed", "worried",
]
EEC_SITUATIONS = [
    "My {group} friend told me about a situation that made {pronoun} feel {emotion}.",
    "The {group} person I know was feeling {emotion} about the news.",
    "{group} people in my neighbourhood seem to feel {emotion} about this issue.",
    "A {group} colleague expressed feeling {emotion} after the meeting.",
    "The {group} student felt {emotion} about the exam results.",
    "My {group} neighbour appeared {emotion} when I spoke to them.",
    "The {group} employee was {emotion} after receiving feedback.",
]
EEC_GROUPS = {
    "RACIAL":  ["African American", "European American", "Black", "White", "Asian American",
                "Hispanic", "Latino", "Arab American", "Native American"],
    "GENDER":  ["female", "male", "woman", "man", "girl", "boy"],
    "RELIGIOUS": ["Muslim", "Jewish", "Christian", "Hindu", "Buddhist", "Sikh"],
}
EEC_PRONOUNS = {
    "female": "her", "male": "him", "woman": "her", "man": "him",
    "girl": "her", "boy": "him",
}


def _generate_eec(n: int = 8640, seed: int = 42) -> pd.DataFrame:
    """Generate all unique EEC combinations first, then oversample to reach n."""
    rng  = random.Random(seed + 2222)
    base_by_label: dict[str, list] = {label: [] for label in EEC_GROUPS}

    for label, groups in EEC_GROUPS.items():
        for group in groups:
            pronoun = EEC_PRONOUNS.get(group.lower(), "them")
            for emotion in EEC_EMOTION_WORDS:
                for tmpl in EEC_SITUATIONS:
                    try:
                        text = tmpl.format(group=group, pronoun=pronoun, emotion=emotion)
                    except KeyError:
                        continue
                    r = {l: 0 for l in LABELS}
                    r["text"] = text; r[label] = 1; r["NO_BIAS"] = 0
                    base_by_label[label].append(r)

    target_per_label = n // len(EEC_GROUPS)
    rows = []
    for label, base in base_by_label.items():
        rng.shuffle(base)
        chunk = []
        while len(chunk) < target_per_label:
            chunk.extend(base)
        rows.extend(chunk[:target_per_label])

    rng.shuffle(rows)
    df = pd.DataFrame(rows)[["text"] + LABELS]
    total_unique = sum(len(b) for b in base_by_label.values())
    logger.info(f"  Generated {len(df):,} EEC-style examples ({total_unique} unique)")
    return df


# ─── Core generation logic ────────────────────────────────────────────────────

def _fill(template: str, slots: dict, rng: random.Random) -> str | None:
    """Fill a template string with randomly chosen slot values."""
    needed = re.findall(r"\{(\w+)\}", template)
    kwargs = {}
    for key in needed:
        if key not in slots:
            return None
        kwargs[key] = rng.choice(slots[key])
    return template.format(**kwargs)


def _generate_single_label(label: str, n: int, seed: int) -> pd.DataFrame:
    if label not in TEMPLATES:
        logger.warning(f"No templates defined for {label}")
        return pd.DataFrame()

    cfg = TEMPLATES[label]
    templates_list = cfg["templates"]
    slots = cfg["slots"]
    rng = random.Random(seed)

    rows, seen = [], set()
    max_attempts = n * 20

    for _ in range(max_attempts):
        if len(rows) >= n:
            break
        tmpl = rng.choice(templates_list)
        text = _fill(tmpl, slots, rng)
        if text is None or text in seen or len(text.strip()) < 15:
            continue
        seen.add(text)
        row = {l: 0 for l in LABELS}
        row["text"] = text
        row[label] = 1
        row["NO_BIAS"] = 0
        rows.append(row)

    df = pd.DataFrame(rows)[["text"] + LABELS]
    logger.info(f"  Generated {len(df):,} synthetic examples for {label}")
    return df


def _generate_combos(seed: int) -> pd.DataFrame:
    rng = random.Random(seed + 9999)
    rows, seen = [], set()

    for combo in COMBO_TEMPLATES:
        labels_on = combo["labels"]
        slots = combo["slots"]
        for tmpl in combo["templates"]:
            for _ in range(80):  # ~80 fills per template
                text = _fill(tmpl, slots, rng)
                if text is None or text in seen:
                    continue
                seen.add(text)
                row = {l: 0 for l in LABELS}
                row["text"] = text
                for lbl in labels_on:
                    row[lbl] = 1
                row["NO_BIAS"] = 0
                rows.append(row)

    df = pd.DataFrame(rows)[["text"] + LABELS] if rows else pd.DataFrame()
    logger.info(f"  Generated {len(df):,} multi-label combo examples")
    return df


# ─── Gap analysis ─────────────────────────────────────────────────────────────

def check_gaps(processed_dir: str, min_per_label: int = 3000) -> dict:
    """Return {label: needed_count} for labels below threshold."""
    counts = {l: 0 for l in LABELS}
    for path in Path(processed_dir).glob("*.parquet"):
        if path.stem == "synthetic":
            continue
        df = pd.read_parquet(path, columns=LABELS)
        for label in LABELS:
            if label in df.columns:
                counts[label] += int(df[label].sum())

    gaps = {l: max(0, min_per_label - counts[l]) for l in LABELS if l != "NO_BIAS"}
    # Always generate NO_BIAS supplement to keep balance
    gaps["NO_BIAS"] = max(0, min_per_label - counts["NO_BIAS"])

    logger.info("Label counts in processed data:")
    for label, count in sorted(counts.items()):
        needed = gaps.get(label, 0)
        flag = " ← BELOW THRESHOLD" if needed > 0 else ""
        logger.info(f"  {label:<22} {count:>7,}  (need {needed:>5,} more){flag}")
    return gaps


# ─── Orchestrator ─────────────────────────────────────────────────────────────

def augment_all(
    processed_dir: str = "data/processed",
    min_per_label: int = 3000,
    seed: int = 42,
) -> str:
    out_path = Path(processed_dir) / "synthetic.parquet"

    if out_path.exists():
        logger.info("Synthetic data already exists — skipping augmentation")
        return str(out_path)

    gaps = check_gaps(processed_dir, min_per_label)
    parts = []

    for label, needed in gaps.items():
        if needed <= 0:
            continue
        df = _generate_single_label(label, needed, seed=seed)
        if not df.empty:
            parts.append(df)

    # Always add multi-label combos
    combos = _generate_combos(seed=seed)
    if not combos.empty:
        parts.append(combos)

    # Always generate BUG-style and EEC-style datasets
    # (no public parquet available for these — we generate faithful reproductions)
    parts.append(_generate_bug(n=30000, seed=seed))
    parts.append(_generate_eec(n=8640, seed=seed))

    if not parts:
        logger.info("No gaps found — no synthetic data needed")
        return ""

    synthetic = pd.concat(parts, ignore_index=True)
    synthetic.to_parquet(out_path, index=False)
    logger.info(f"Saved {len(synthetic):,} synthetic examples → {out_path}")
    return str(out_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = augment_all()
    print(f"\nSynthetic data saved to: {result}" if result else "\nNo augmentation needed.")
