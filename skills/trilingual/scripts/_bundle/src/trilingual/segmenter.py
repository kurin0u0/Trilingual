"""Japanese script & morphological segmenter and Trilingual stratum classifier."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from .lexicon import Lexicon, get_default_lexicon
from .models import ConvertOptions, Stratum, Token

# Character range helpers
_KANJI_RE = re.compile(r"[\u4E00-\u9FFF\u3400-\u4DBF々]")
KATA_RUN_RE = re.compile(r"[\u30A1-\u30FA\u30FC]+")  # Katakana + prolonged sound mark ー
_HIRA_RE = re.compile(r"[\u3041-\u3096\u309D-\u309F]")
_CLOCK_RE = re.compile(r"(?<![A-Za-zＡ-Ｚａ-ｚ0-9０-９_＿])([0-9０-９]{1,2})[時时](半)?")
PER_PERSON_RE = re.compile(r"(?:([0-9０-９]{1,3}(?:[,，][0-9０-９]{3}){1,3}|[0-9０-９]{1,12})([万萬億亿]?)|([〇零一二三四五六七八九十百千万萬億亿]{1,24}))[ \t　]?人(?=[ \t　]?(?:当た?り|あたり))")
_LATIN_NUM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./:+#'-]*")
_SPACE_PUNCT_RE = re.compile(r"[\s、。，．！？!?,.;:：；「」『』（）()［］\[\]【】…—―・\-\"'’”“\n\r\t]+")

# Before another kanji, the last character may begin the next compound
# (審査書類 = 審査 + 書類). Conversion and annotation checks share the rule.
COMPOUND_BOUNDARY_RE = re.compile(r"(?:[中書书表]|食[後后]|[人員员査查]数|員長|员长|究所|査[後会時外内上人順印歴局団証代期]|查[后会时外内上人顺印历局团证代期])$")

# えらんで selects a headcount, 数えらんない is a contracted negative.
_COUNT_VERB = r"数え(?!ら(?:[ばびぶべぼ]|ん[だでどじ])|っと)"

# A following kanji can start a predicate with an omitted particle
# (審査代払って, 報告書送信). Split these suffixes only for known overlaps
# like 審査 + 代金 or 審査 + 書類. Include the simplified display forms.
_NOUN_CONTINUATIONS = {
    suffix: re.compile(f"[{following}]")
    for suffixes, following in (
        ("数", "学字値值量式理列軸轴直論论珠人億亿兆十百千万萬日週周年月時时秒回枚冊册台個个"),
        ("所", "属在有要定得持管轄辖蔵藏用感望見见作謂谓"),
        ("書书", "類类籍面式状店道法記记物庫库評评名架簡简房留体斎画誌士"),
        ("表", "示現现情面紙纸記记彰題题明裏里演象計计決决層层"),
        ("順顺", "位序番調调延次路応应守当當逆不風风列"),
        ("印", "刷象章鑑鉴紙纸字影税判面記记画肉璽"),
        ("歴历", "史代年程"),
        ("局", "長长面部員员所番地勢势"),
        ("団团", "体員员長长結结地隊队子扇"),
        ("証证", "明拠据券言人跡迹憑凭紙纸印"),
        ("代", "行理金表替用価价償偿官数名署車车休納纳謝谢"),
        ("期", "間间日限末中初首待別别数年刊前後后"),
    )
    for suffix in suffixes
}

# A native 長 compound can overlap a title. Derive the available nouns
# from the active lexicon. 長引く needs an inflection, not a noun ending.
_LONG_FORMS = r"(?:引(?!く(?:[手て](?:あまた|[数數]多)|に(?:も|は)?[引ひ]け)|こうにも[引ひ]け)(?:く|い[たて]|か(?:な[いくかけき]|ず|ぬ|せ|れ)|き(?=$|[、,，。．.!！?？…]|ま[すしせ]|そ[うっ]|すぎ|過ぎ|がち|な[がさ]|た[いくがかけ]|つつ|やす|にく)|け(?:ば|れ)|こ[うっ])|[時时][間间]|距[離离]|方形|所(?![属在有要定得持管轄辖蔵藏用感望見见作謂谓])|年(?![内末始頭头初齢龄代度収收金俸月間间数次表中号賀贺休寄頃资資])|期(?![日末限待首別别])|文(?![書书章化字面部学献庫库法系芸体])|[短編篇编线線])"
_LONG_NOUN_END = r"(?=$|[、,，。．.!！?？…「」『』：:；;\sをがのにはもしでだとへや]|す[るれ]|せ[ずぬ]|さ[せれ]|でき|出来|じゃ|から|より|って|なら|な[のん]|さえ|させ)"
_NOUN_CONTINUATIONS["人"] = re.compile(rf"(?!{_COUNT_VERB})" + _KANJI_RE.pattern)


def _long_noun_tails(lex: Lexicon) -> tuple[str, ...]:
    return tuple(w[1:] for w in lex.jukujikun_kun if len(w) > 1 and w.startswith("長") and w != "長引")


@lru_cache(maxsize=16)
def _long_continuation(tails: tuple[str, ...]) -> re.Pattern[str]:
    if not tails:
        return re.compile(_LONG_FORMS)
    nouns = "|".join(re.escape(tail) for tail in tails)
    # Prefer the complete word 生きがい unless が starts a phrase such as
    # がいちばん. The の and や in 押しのけて and 押しやすい also belong inside a word.
    return re.compile(
        rf"(?:{_LONG_FORMS}|(?!生きがい(?!い|ち(?:ばん|番)|かに|けな|つ(?:も|か|まで|から)|ま(?:も|は|まで)|や(?:だ|な|に|で)))(?!押し(?:(?:にく|やす)い|に(?:弱|よわ)|が(?:強|つよ)|の一手|も押され|[ 　]*(?:[*][*])?button\b|のけ(?=$|[^ぁ-ゖ]|[てたるらろずぬよ]|ま[すしせ]|な[いくかけがさ]|させ|れば|ち[ゃま])|や[らりるれろっ]|のば[さしすせそ]|の[びせ][たてる]|わけ[たてる]|もど[さしすせそ]|はじ[めま]|とお[さしすせそ]))"
        rf"(?:{nouns})(?!{_DIFFICULTY}|がち(?![ゃゅょい])|{_COMPOUND_VERB}){_LONG_NOUN_END})"
    )


def compound_continuation(word: str, lex: Lexicon | None = None) -> re.Pattern[str]:
    if word[-1] in "長长":
        return _long_continuation(_long_noun_tails(lex or get_default_lexicon()))
    return _NOUN_CONTINUATIONS.get(word[-1], _KANJI_RE)


# A noun after the verb stem must itself end at a word boundary.
# Keep かた before 正しい, 面倒, 向いて and other independent words.
_METHOD_NOUN = re.compile(r"方(?:法(?![律令規规人務务廷学則则要])|式(?![典場场])|[針针](?![金路])|位(?=角|[磁記记])|面(?![倒白接談谈積积目影会])|向(?![いきけ]|か(?:[いうわえっおずせぬ]|な[いくかけ])|こう|く(?!らい)|上|[合あ][いうわっ]))")

# いとこに follows 報告書. 書いといて contracts 書いておいて.
# とかね and とかなら follow a noun. A contraction of ておく takes a
# verb ending, as in 助けとかなきゃ. Share this test with 探しとかなきゃ.
_TE_OKU = (
    r"と(?:い(?:て|た(?!わ[らりるれろっ]|しま[すしせ]))"
    r"|か(?:な(?:い|く|かっ|け|きゃ|あかん|$|[^ぁ-ゖ])|ね[ばえぇー]|ず|んと)"
    r"|き(?:ま[すしせ]|た[いくかけ]|な(?:よ|さい|$|[^ぁ-ゖ])|ゃ)"
    r"|く(?!らべ|べつ)|け(?=$|[^ぁ-ゖ]|[よねやなっとばるれてたず]|そう|ま[すしせ]|ん(?:[のだな]|$|[^ぁ-ゖ]))"
    r"|こ(?:う(?!い[うっ]|した)|(?=$|[^ぁ-ゖ]|っ?[かよねな](?=$|[^ぁ-ゖ]|[なねよぁあ])|っ(?=$|[^ぁ-ゖ]|て))))"
)
# Require evidence of a predicate after an omitted を. The start of しか, すら,
# かな, くらい or けど alone must not split a compound such as 報告書.
_GODAN_A = r"(?:な(?:い|く|かっ|け|きゃ|さそう|そ[うっ])|ね[ばえぇー]|にゃ|ざ[るらりれ]|され|[れせ](?=$|[^ぁ-ゖ]|[るたてずぬろ]|な[いくけか]|れ[ばる]|ま[すしせ]|よう|ち[ゃま]|そう|られ|すぎ)|ず(?=$|[^ぁ-ゖ]|に|と[もは]|じまい)|ぬ|ん(?=$|[^ぁ-ゖ]|[よねぞわ]|と(?=$|[^ぁ-ゖ]|い|も)|で(?:は|も|いい|くれ|す|お[いく])|な(?:い|く|きゃ)|けど|けれど|の(?:か|で|に)|から|なら|ため))"
# くんない contracts くれない. Distinguish いただけない from 書いた + だけなのに.
_DOCUMENT_FOLLOWER = r"(?:(?:くち(?:ばし|びる|ぶえ|ぐせ|もと|こみ|どけ|げんか)|いた(?:ち(?!がう[一-龯々])(?:ごっこ)?|ずら|がみ|まえ|みどめ))(?=$|[^ぁ-ゖ]|[のはもがをとやでにへだ]|から|まで|らし[いくかけ]|って)|く(?:ださ|れ|らい|ん(?:な(?:い|く|かっ|けれ|きゃ)|ね))|いただ(?:[いかきくこ]|け(?:[るまれたてずぬん]|そう|な(?:い|く|かっ|け|きゃ|さそう))))"
# A verb ending can license an additional kana stem (書きそびれた, 探し歩いた).
_INFLECTED_END = (
    r"(?:[っいし](?:[たて]|ち[ゃま]|と[いくかけこき])|[いん](?:[だで]|じ[ゃま]|ど[いくかけこき])|[いきぎじちにびみりえけげせぜてねへべめれ](?:[たてずぬるろ]|な[いくかけ]|れば|よう|ち[ゃま]|と[いくかけこき]|そう|られ|させ)"
    r"|[いきぎしじちにびみりえけげせぜてねへべめれ](?:ま[すしせ]|な(?:がら|さい)|た[いくかけ]|つつ|そう|やす|づら|にく)|[わかがさたなばまら](?:な[いくかけ]|[ずれせぬん])|[おこごそとのぼもろ]う|[えけげせぜてでねべめれ]ば|[いきぎしじちびみりえけげせぜねべめれ](?=[直始終続上切合込抜間付忘])"
    r"|[うくぐすつぬぶむる](?=$|[^ぁ-ゖ]|[なよねぞわかともがしけのらんはべだ]))"
)
# A plain verb can end a clause or modify a following noun. Match a particle or grammatical continuation, not the start of すばやく.
_FINAL_PARTICLES = r"(?:もん(?:だ(?:から|し|よ|ね|ろう)?|で(?:す|しょ|した)?|(?:じゃ|では)な(?:い|く|かった)|か|な)?|し|っ(?:け|しょ|す|さ)|でしょ|じゃ(?:ん|ない)|かしら|かな|かい|だい|[よねなさわぜぞ])[よねなさわぜぞかぁあぇえぉおっー〜～]*(?=$|[^ぁ-ゖ]|って|と|なんて|なんか|だって|っつ|っちゅ)"
_PLAIN_END = (
    rf"(?={_FINAL_PARTICLES}|$|[^ぁ-ゖ]|[のぜぞが]|ん(?=$|[^ぁ-ゖ]|[のだでじかよ]|な(?!り))|わ(?=$|[^ぁ-ゖ]|[ねよ])|ね(?:$|[^ぁ-ゖ]|え)|よ(?:$|[^ぁ-ゖ]|[ねなう])|っ(?:て|た(?:って|ら)|きゃ|けど|ちゃ(?:あ|う|いけ|だめ|なら|な[いく]|[駄困])|ぽ(?:[いくさ]|かっ|けれ|そう)|つ(?:う|ー|っ[たて]|わ[なずれせぬん]|えば|いま[すしせ])|ちゅう)|なら|なんて|なの|な(?=$|[^ぁ-ゖ]|[よねあぁ])"
    r"|か(?=$|[^ぁ-ゖ]|[らなもいどとはがをのにでし]|って|すら|さえ|だけ|なんて|わか|たち)|と(?:$|[^ぁ-ゖ]|き|こ|[いおもてす]|し(?:て|た|よう|ない|なかっ|ます|まし)|す(?:る|れ|べき)|な(?:る|れ|っ|り|ら)|は|か)|[だた]け|だろ|ため|たび|つもり|まで|まえ|まま|まい|しか"
    r"|そう(?:[でだなよね]|$|[^ぁ-ゖ])|みた[いくかけ]|みて[ぇえ]|わけ|より|で(?:す|しょ|は)|うち|に(?:は|も|し[てろた]|つ[れいけ]|あた|せよ|かぎ|(?=[一-龯々])|ちがい|きま[らりるれろっ]|こした|したが|ともな|いた[らりるれろっ]|すぎ|た[るりえ]|かた[いくかけ]|やむを)|ほか|ばかり|たんび|くらい|ぐらい|ついで|べく|べから|さえ|なんか|たって|くせに"
    r"|はず|はめ|せい(?:で|か|だ|に|も|な|じゃ|$|[^ぁ-ゖ])|わり(?:に|と)|おかげ|かい(?:が|は|も|の|だ|を|あり)|きっかけ|かぎり|やくそく|じゅんび|したく|かくご|すべ(?=が|は|を|も|の|に|$|[^ぁ-ゖ])|ばっかり|ゆとり|よゆう|りゆう|いみ|かち|けいかく|よてい|たのしみ|おそれ|いっぽう|ほかない|かわりに|べき|べし|こと|もの|ほど|ほう|けど|けれど|どころ|らし[いくけかさそ]|よう|(?:すべて|それぞれ|ほとんど|いくつか|ひとりひとり|ひとつひとつ)の|あらゆる|ひと|ひま|じかん|あいだ|なり|そばから|や(?:いなや|否や)|うえ(?:で|に|は|の)|(?:あなた|きみ|わたし|わたくし|ぼく|おれ|かれ|かのじょ|みんな|みなさん|みなさま|ひとたち|やつ|やつら|こども|ともだち|せんせい|だれか|だれ|どなた)(?=$|[^ぁ-ゖ]|たち|[へにをのはもがでとやしか]|から|より|だ[けったよね]|です|なら|って)|あと|ばあい|とちゅう|さい(?=[にのはも])|まぎわ|ひつよう|きかい|じゃ|し(?=$|[^ぁ-ゖ]))"
)
# In 書きそびれた the second verb must attach directly. Do not
# skip an unrelated kana noun and its particle (報告書きずがついた),
# or interpret the long vowel of きちょうな as a final verb う.
_KANA_COMPOUND = r"(?:[あいうえおかきくけこさしすせそただちつてとなにぬねのはひふへほまみむめもやゆよわ](?:(?![ゃゅょ]う|[をはの]|が(?![えらりるれろっ])|に[はも]|で[はも]|だ[っろ]|[っん][たてだで])[ぁ-ゖ]){0,2}?|のが|あらため)" + _INFLECTED_END
# An adverbial adjective can modify a separate predicate (長くがんばる).
_LENGTH_ADVERB = r"(?:[ぁ-ゖ]{1,8}[りくにとで]|ひたすら|よく|ずっと|もっと|きっと|ちゃんと|ずいぶん|たいへん|いっしょうけんめい)[一-龯々]{1,4}(?=[あいうえおかきぎくけがしすせさつちたてでとっらりるれろなまみむめもんわ])"
_LENGTH_PREDICATE = r"(?:(?!を|が(?!ん)|[のでに][はも])[ぁ-ゖ]){0,6}?" + _INFLECTED_END
_I_END = (
    r"(?=$|[^ぁ-ゖ]|ま[すしせ]|た[いくけが]|たか[っろ]|な(?:がら|さい|よ|$|[^ぁ-ゖ])|さえ|はし|もし|もせ|っぱなし|つつ|そう"
    rf"|に(?:い[くっ]|く|き[たて]|[行来])|やす|づら|がた|すぎ|かけ|ゃ|{_KANA_COMPOUND})"
)
_WRITE_I = (
    r"き(?!わ(?:めて|ま[らりるれろっ])|ち(?:んと|っと)|っ(?:と|ちり|かり|かけ|ぱり)|れい|らい|い[てた]|ま[らりるれろっ]|たな[いくかけさ]|ょ[うお]|のう|み(?=$|[のはがにもをへ])|ゅう|ぼう|た(?=$"
    r"|[^ぁ-ゖ]|[よのねらん]|か(?![っろ]))|て(?:る|い[たまる])|に(?:い[らりるれろっ]|な[らりるれろっ]|[しす]|かけ|せず)|けん|びし"
    r"|づ[かきくけこい]|こえ|つ(?:い(?![だで])|く(?![らりるれろっさしすせそ])|かっ|さ|そう)|げん)"
)
# Both 書ける and 発てる take the same potential and imperative endings.
_GODAN_E_END = (
    r"(?=$|[^ぁ-ゖ]|[たてるぬ]|ず(?=$|[^ぁ-ゖ]|に|と[もは]|じまい)|ん(?=$|[^ぁ-ゖ]|[のだ]|で(?:す|し|も|$|[^ぁ-ゖ])|か(?=$|[^ぁ-ゖ]|な[ぁあ]?(?:$|[^ぁ-ゖ]))|[よなわ](?=$|[^ぁ-ゖ]|ね)|けど|けれど|じゃ)|れ(?:ば|る)|りゃ|ま[しすせ]|な(?:い|く|かっ|け|きゃ|さそう|そ[うっ])"
    r"|ね[えぇー]|よ(?=$|[^ぁ-ゖ]|[うねな])|ば|そう|さえ|と(?=$|[^ぁ-ゖ]|[い言思])|っ(?=$|[^ぁ-ゖ]|て|たら)|ち[ゃま])"
)
# 書こっか is a volitional, こっち and そっと begin separate words.
_VOLITIONAL_END = r"(?=$|[^ぁ-ゖ]|う(?!言[いうえおわっ]|思[いうえおわっ])(?=$|[^ぁ-ゖ]|[かとねよぜぞなっが]|じゃ|では|にも|も(?:の|ん|し|な|と|$|[^ぁ-ゖ])|まい|たって)|っ?(?:か|よ|ね)(?=$|[^ぁ-ゖ]|[なあぁいよね])|っ(?=$|[^ぁ-ゖ]))"
# 力む is mixed. The on'yomi stem りき takes Mandarin, the ending
# stays Japanese. The 力 in 審査力を高める belongs to the noun.
_RIKIMU = re.compile(
    r"力(?:む(?=$|[^ぁ-ゖ]|[とんかなのよねぞがしけま]|って|なら|ため|わけ|たび|べき|らし|そう|よう|より|ほど)"
    r"|ま(?:ず(?=$|[、。！？!?…」』]|に|と[もは]|じ)|な[いくかけき]|ね[ばえぇ]|[せれぬん]|ざ[るられ])|ん(?:[だで]|じ[ゃま]|ど[いく])"
    r"|み(?=$|[^ぁ-ゖ]|ながら|た[くかけ]|ま[しすせ]|すぎ|そう|やす|にく|つつ)"
    r"|め(?=$|[^ぁ-ゖ]|[たてるばよなずぬ]|ま[すしせ]|れ[ばる])|も(?:う(?=$|[、。！？!?…」』]|と(?!ころ|ても)|[かよねな](?=$|[^ぁ-ゖ]))|っか(?=$|[^ぁ-ゖ]|[なねよ])))"
)
# 量って and 会って can also be complete nouns followed by って.
# Require a verb continuation, e.g. 量ってください or 会ってから.
_TE_VERB = (
    r"て[、,， \t　]*(?=$|[。！？!?…」』]|[ねよ](?=$|[ねよなっぁあぇえー〜～、。！？!?…」』])"
    r"|(?:くだ|下)さ[いっらるれ]|くれ(?!ぐれ)|み(?:[たてるよ]|ま[すしせ])|い(?:[たてる]|な[いくけか]|ま(?:す(?!ぐ)|し[たてょ]|せん)|ながら)"
    r"|お(?:い[たて]|く|こう)|[ほ欲]し[いくかけ]|から|しま[っいうえおわ]|もら[っいうえおわ]|も(?:いい|大丈夫|良[いく])|あげ|いただ[きくいかけ]|頂[きくいかけ]|き[たて]|来[るたていなまれらよずぬん])"
)
_NATIVE_TAIL = re.compile(
    r"(?:率い(?:[るたてろずぬ]|ま(?:す(?!ぐ)|し(?!がた)|せ)|な[いくかけ]|れ[ばる]|られ|よう|ち[ゃま]|やす|にく|ながら|つつ|[続始終]|つづけ|させ|そ[うっ])"
    r"|量(?:る|り"
    rf"|ら(?:な[いくかけき]|[れせずぬん]|ねば)|れ(?=$|[^ぁ-ゖ]|[たてばるずぬよ]|ま[すしせ]|な[いくかけ])|ろ[うっ]|っ(?:た|ち[ゃま]|と[いくかけこき]|{_TE_VERB})))"
)
# After 翌日, distinguish the timetable suffix 発 from the verb 発つ.
_DEPARTURE = re.compile(
    rf"発(?:つ{_PLAIN_END}|ち(?=$|[^ぁ-ゖ]|ま[すしせ]|た[いくけが]|たか[っろ]|な(?:がら|さい|よ|$|[^ぁ-ゖ])|さえ|はし|もし|つつ|そう|に(?:行|い[くっ]|来|き[たて])|やす|にく|づら|がた|すぎ|かけ)|た{_GODAN_A}|っ(?:た|{_TE_VERB}"
    r"|て[、,， \t　]*(?=いっ(?:た|て(?![たい]))|すぐ|まもなく|しばらく|以来|から|は(?:いけ|だめ)|[0-9０-９一二三四五六七八九十数半]+(?:年間|ヶ|か|日後|週間|時間|分後|分間|月後)|[行向帰戻着出乗走歩旅到経移発通越過泊立飛去][いかきくけこえっりるられろたてましす]|[^、,，。．.!！?？…「」『』：:；;\s]{1,16}(?:に|へ|まで|を|から)(?:[着向帰戻到入発通渡経乗越過泊飛]|行(?!き先)|出(?![発发][一-龯々])|つ[いく]|むか|かえ|い[くっ]))"
    rf"|ち[ゃま]|と[いくかけこき])|て{_GODAN_E_END}|とう)"
)
_JOURNEY = re.compile(r"[^、,，。．.!！?？…「」『』：:；;\r\n]{0,32}?(?:(?:向か|[帰归戻回渡走]|立ち寄|のぼ|もど|かえ|むか)[っいらりるれろ]|[行着][かきくけこいっ]|移[動动]|出[発发]|到着|[帰归][宅国京省]|移[転转]|宿泊|[一二三四五六七八九十何連0-9０-９]泊|乗[換りっ]|[経经]由|通[過过]|合流|再会|旅立|引っ越|出かけ|過ご|歩[きいく]|たどり着|辿り着)")
# The complete question distinguishes 何時ですか from 何も and いつもの.
_SCHEDULE_QUESTION = re.compile(r"(?:(?:本当|ほんと(?:う)?)(?:に)?|どういう(?:こと|意味)|(?:いう)?(?:こと|意味)|(?:(?:次|出[発发])は|だいたい|大体|いったい|具体的に(?:は)?|正確には|つまり)?(?:どう|どこ(?:から|まで|の[駅驿]|[発发])?|どんな(?:意味|[話话]|こと|便)|いつ|なに|何(?:[時时](?:何分|半|台)?|日|月(?:何日)?|曜(?:日)?|分|便|番[線线])?)(?:ごろ|ころ|[頃顷]|[くぐ]らい|位|あたり|辺り|前[後后]|すぎ|過ぎ)?(?:から|まで|の(?:[話话]|こと|意味|便|[予预]定|出[発发])|ということ)?)(?:です|でし(?:た|ょう)|な(?:の|んです)|だ|じゃない|って)?[かなのねよっけー〜～]*(?=$|[。．.!！?？…」』])")
# Ask about departure itself (何時発, 何時に出発する), not a later arrival.
_DEPARTURE_QUERY = re.compile(r"(?:(?:次|出[発发])は|だいたい|大体|いったい|具体的に(?:は)?|正確には|つまり|朝|午[前後后]|夜)*(?:何(?:[時时](?![間间])(?:何分|半|台)?|日|月(?:何日)?|曜(?:日)?|分)|いつ(?!も|か))(?:ごろ|ころ|[頃顷]|[くぐ]らい|位|あたり|辺り|前[後后]|すぎ|過ぎ)?(?:から|の|に|には|に[駅驿]を)?(?:出[発发]|[発发](?:[車车進进つ]|ちま[すしせ])?|[出で](?:[るた]|ま[すしせ]))(?=$|[のんはをにがでだなすしさせそかとよねもら]|[予预]定|[時时]刻)")
# 何時発の列車に乗った asks about another ride. In 何時に出るか
# 時刻表で確認した, the particle marks the means of checking the time.
_INDIRECT_TIME = re.compile(r"(?:する|した|している)?(?:なの|の|んだ|んです)?か")
_KANA_SERVICE = re.compile(r"(?:する|した|している)?の?か[ぁ-ゖ]+(?:[0-9０-９]*[号號])?(?:の[一-龯々ァ-ヺーA-Za-z 　]+)?\Z")
_TIME_CHECK = re.compile(r"(?:[確确][認认]|[調调]べ|[確确]かめ|[聞闻訊]い|[問问]い合|[検检]索|チェック|しらべ|たしかめ|きいて|かくにん)")
_RIDE_NAME = re.compile(r"(?:「[^、,，。．.!！?？…「」『』：:；;\r\n]+」|『[^、,，。．.!！?？…「」『』：:；;\r\n]+』)(?=[号號のにをでへ行0-9０-９])")
_RIDE_CASE = re.compile(r"(?:に|を|へ|で(?!す|し[たょ])|から|まで)")
_RIDE_ACTION = re.compile(r"(?:[乗乘の][っりるられろ換]|[帰归戻渡走][っりるられろ]|向か|降り|[行着][かきくけこいっ]|[来來][たるてま]|かえ[っりるられろ]|もど|むか[いうえっ]|[いゆ][くっ]|おり|[間间]に合|移[動动]|到着|出[発发]|[乗乘][車车船]|搭[乗乘]|[選选][ぶびばべん]|(?:[予预][約约]|利用)[しすさで]|使[っういわ]|取[っりるられ]|待[ちつったて]|[買买][っいうわ]|逃[しすさ]|[見见]送|出かけ|出掛|[乗乘][継继换]|[見见]逃|駆け込|飛び乗|(?:つか|捕)まえ|[確确]保|手配|[购購]入|キャンセル)")
_REPORT_PAUSE = re.compile(r"[、,， \t　]*")
_REPORT_END = re.compile(r"[、,，。．.!！?？…「」『』：:；;\r\n]|翌日[発发]って")
_DIFFICULTY = (
    r"(?:にく|がた(?!め)|づら|やす)(?:い(?=$|[^ぁ-ゖ]|[ねよがとものんぞなわは]|し(?=$|[^ぁ-ゖ])|です|だ|けど|けれど|から|かも|か(?=$|[^ぁ-ゖ])|らし|って|でしょう)"
    r"|く(?=$|[^ぁ-ゖ]|[てなはも]|あり|する|し[たて])|か[っろ]|けれ|さ(?=$|[^ぁ-ゖ]|[がはもをにの])|そう|すぎ|過ぎ|め|[！!？?…])"
)
_POLITE_END = r"(?:くださ|下さ|いただ|頂|願|お願|おねが|し[たてまなよ]|す[るれ]|なさ|にな[りるられろっ]|(?:いた|致)[しす])"
# Match whole reporting terms in either position. 案内された can
# introduce a timetable label, whereas 案内所 can be a destination.
# 知らせ can be a noun. A notice can arrive, or merely cause surprise.
# A noun can start with 言い, 聞き, 書き or 知り. Require a
# predicate continuation before taking the stem as reported speech.
# 思い知る and 見知る are independent verbs, not timetable reports.
_REPORT_KNOW = r"(?<![見见み])(?<!思い)(?<!おもい)(?<!推し)(?<![計测測]り)(?<!察し)(?<!窺い)知"
_REPORT_STEM = rf"(?:[聞闻書书]き|[言云]い|[伝传]え|{_REPORT_KNOW}り)"
_EXTENDED_REPORT = (
    rf"(?:[お御]{_REPORT_STEM}{_POLITE_END}|[ご御](?:案[内內]|[説说]明|通知|[連连][絡络]|[報报]告){_POLITE_END}|[伝传]え(?:ちゃ|ちま|{_TE_OKU})"
    rf"|{_REPORT_STEM}(?:{_DIFFICULTY}|そびれ|(?:忘|わす)れ|損(?:ね|な)|[間间][違违]え|まちがえ|かね[るたてなま]|[遅迟]れ|直[さしすせそ]|続け|つづけ|終[わえ]|お[わえ][ったる]|始め|はじめ|切[らりるれろっ]|きれ[なずたてるま]|すぎ|過ぎ))"
)
_REPORT_DEGREE = re.compile(r"(?:[言云](?:え|い(?:表せ|切れ|きれ|尽くせ|つくせ|よう(?:も|の)))|[聞闻](?:こ)?え|[伝传]え(?:られ|切れ|きれ)|[書书]け)(?:な(?:い|かった)|ぬ|ん)(?:ほど|程|[くぐ]らい|位)")
_SENTENCE_ADVERB = re.compile(r"(?:(?:[言云]う|いう)(?:(?:まで|迄)も(?:なく(?:ても?)?|(?:ない|なかった|ありません|ございません)(?:こと)?(?:だ|です)?(?:が|けど|けれども?))|に(?:及|およ)ばず|なれば)|[言云]わ(?:ずもがな|ずと知れた|ば)|[言云]いようもなく|[言云]い(?:[難难]い|がたい)(?:ほど|くらい)|[言云]ってみれば|(?:正直|率直|端的|控えめ|簡単|[結结][論论]から|[簡简]潔|はっきり|ひと言で|一言で)(?:に|と)?[言云](?:うと|えば(?!いい|よい|良い)|って(?!く(?:れ|ださ)|[下ほ欲]|い[るてたまな]|もら|きた|来|しま|あげ|いただ)(?=.))|知ら(?:ず知らず(?:のうちに|の[間间]に)?|(?:ない|ぬ)(?:うち|[間间])に))")
_REPORT_I_END = r"(?=$|ま(?:す(?!ます)|し[たてょ]|せん)|た(?:[いく]|か[っろ]|けれ|が[らりるれろっ])|な(?:さい|がら)|つつ|そう|に(?:[行来]|い[くっ]|き[たて])|ふら[さしすせそ])"
_SCHEDULE_REPORT = re.compile(rf"(?:{_EXTENDED_REPORT}|(?<!を)(?:[聞闻](?:[いかくけ]|こ(?=う)|き{_REPORT_I_END})|[書书](?:[いかくけこ]|き{_REPORT_I_END})|[言云](?:[っうえわ]|い{_REPORT_I_END})|[伝传]え(?=$|[たてるらなよろずぬんれ]|ま[すしせ]|に(?:[行来]|い[くっ]|き[たて]))|{_REPORT_KNOW}(?:[っる]|り{_REPORT_I_END}|ら(?!せ)|らせ(?=[たてるなずぬらよれろま]|し[たてま]|す[るれ])))(?![一-龯々ァ-ヺー]|ず|ぬ|な(?:い|かった)(?:で|まま|[ 　]*[一-龯々ァ-ヺA-Za-z]|まち|ひと|ところ|みち|ばしょ)|な(?:くて|がら)|あ[いうっ])|(?:[記记][載载]|明[記记示]|印刷|表[示記记]|[説说]明|案[内內]|通知|(?<!から)[連连][絡络])(?=済|$|[すしせさ]|で[きす]|だ[っよね]|を(?:し|す|受))|(?:知らせ|通知|[連连][絡络]|案[内內]|[説说]明|[記记][載载]|明[記记示]|表[示記记]|印刷)(?=(?:が|は|も)[^がはを]*?(?:届[かきくけこい]|来[るれよたていまなず]|出[たてるまな]|入[っりるられろ]|あ[っるりれ])|を[^がはを]*?(?:受け|貰|もら|聞|頂|いただ)|によ(?:る|れば|って))|[決决]ま)")
_JOURNEY_ACTION = re.compile(r"[^を、,，。．.!！?？…「」『』：:；;\r\n]{1,24}?(?:[をでへに]|から|まで)[^を、,，。．.!！?？…「」『』：:；;\r\n]{1,24}?(?:[たてだるうくすぐつぶむぬ]|ま[すしせ]|な[いくかけ])")
_DEPARTURE_POINT = re.compile(r"(を|から)(?:[、,， \t　]*(?:ようやく|やっと|いよいよ|ついに|とうとう|なんとか|どうにか(?:こうにか)?|どうしても|もう|つい|やむなく|すぐ(?:に)?|さっそく|さすがに|いったん|いちど|しぶしぶ|ひっそり(?:と)?|こっそり(?:と)?|けっきょく|やはり|やっぱり|(?:あわ|慌)てて|急いで|思い切って|人知れず|(?:[一-龯々]{1,5}|ひとり|ふたり|みんな)で|[ぁ-ゖ]{1,7}(?:かに|しく|っと)|[予预]定(?:通り|どおり)に?|[予预]定より(?:早|遅|迟)く|(?:(?![をはが]|[いしっん][たで]|たら|てから)[ぁ-ゖ]){0,10}[一-龯々]{1,5}(?:(?![てでをはが]|[っん][たで]|たら|[るたうむくすつ](?:とき|あと|まえ|ため|ころ|ところ|たび))[ぁ-ゖ]){0,7}[くに]|[結结]局|急(?:遽|きょ)|早速|突然|遂に|漸く|何とか|何故か|一旦|[無无]事|当初の[予预]定通り)(?:も|は|こそ|さえ|すら|だけ|まで)?){0,3}[、,， \t　]*翌日\Z")


# A location can remain the object of 発つ across a longer description
# of how or when the speaker left. Do not cross a completed predicate.
_LOCATION_OBJECT = re.compile(r"(?:[家宅宿館馆駅驿港寮国町村市県县街京都府区阪里校島岛荘庄]|ホテル|アパート|マンション|キャンプ場|ふるさと|故[郷乡]|[現现]地|滞在先|[職职][場场]|空港ビル|会社|会[場场]|基地|(?:[*][*])?(?:hotel|apartment|condominium)(?:[*][*])?)[ 　]*(を|から)([^を。．.!！?？…「」『』：:；;\r\n]{0,30})翌日\Z")
# A place marked by から can also be the source of a timetable report.
# Distinguish contacting someone after leaving from 連絡が来た.
_AFTER_LEAVING = re.compile(r"[^、,，。．.!！?？…「」『』：:；;\r\n]{0,24}?(?:(?:[連连][絡络]|通知)(?:し|す[るれ]|せず|を(?:入れ|取|と[っりる]|し)|[一-龯々ァ-ヺー]{1,10}を)|(?:手紙|日[記记]|[報报]告[書书]?)を[書书][いかきくけこ])")
_MANNER_END = re.compile(r"(?:[にくでとず]|ながら|[のるいた]中|通り|どおり|まま|きり|きょう|今日|今朝|早朝)(?:も|は|さえ|すら|だけ|こそ|まで)?[、,， \t　]*\Z")
_INTERVENING_ACTION = re.compile(r"(?:[し見出着れっいきけえめべげね][たて](?!も)|ん[だで]|てから|たら|(?:[るうすむくつた]|ない)(?:前|[後后]|[時时]|まえ|あと|とき|ため|とこ|ころ|たび|まで|の[にで]|から|わけ|[予预]定)|[でて]すぐ|終わ(?:り|っ))")


# 駅を利用する人に describes the listener. 書いてある describes
# the quoted label even when the ticket is then handed over (を渡す).
_LOCATION_MODIFIER = re.compile(r"(?:[るうすむつ]|[いけしせれめべてね見みっ]た|[んい]だ|ない|なかった|[行書聞開届]く)(?!中(?:で|$))(?=[一-龯々ァ-ヺ]|ひと|かた|つもり|よてい|はず|とき|ところ|こと|もの|ため)")
_QUOTED_LABEL = re.compile(rf"(?:[明は]っきり(?:と)?|ちゃんと|きちんと|大きく|小さく|ここに|そこに|[券紙票]面に|チケットに|(?:[*][*])?ticket(?:[*][*])? *に|まだ|もう)*(?:[言云](?:わないで(?:(?:下|くだ)さい|くれ)|う(?:人|ひと)(?:も|が)い)|[書书]い[たて]|[書书]かれ|かいてあ|(?:[記记][載载]|明[記记示]|印刷|表[示記记]|[説说]明|案[内內])(?=済|$|[すしせさ]|で[きす]|だ[っよね]|を(?:し|す|受))|[言云](?:[っうえわ]|い{_REPORT_I_END})(?![一-龯々ァ-ヺー]|ず|な(?:い(?:で|まま)|くて|がら))|いう(?:こと|意味|[一-龯々])|どういう(?:意味|こと)|[聞闻]い[たて]|[伝传]え(?=$|[たてるらなよろずぬんれ]|ま[すしせ]|に(?:[行来]|い[くっ]|き[たて])))")


# An explicit origin can introduce a later question or a letter. Check
# which noun the reporting verb takes, in either order (道を駅員に聞く,
# 駅員に道を聞く). A printed timetable on a ticket is still a quotation.
_REPORT_VERB = re.compile(rf"(?:{_EXTENDED_REPORT}|[聞闻](?:[いかくけ]|こ(?=う)|き{_REPORT_I_END})|[書书](?:[いかくけこ]|き{_REPORT_I_END})|[伝传]え(?=$|[たてるらなよろずぬんれ]|ま[すしせ]|に(?:[行来]|い[くっ]|き[たて]))|[言云](?:[っうえわ]|い{_REPORT_I_END})|{_REPORT_KNOW}(?:[っる]|り{_REPORT_I_END}|ら(?!せ)|らせ(?=[たてるなずぬらよれろま]|し[たてま]|す[るれ]))|知らせ|[報报]告|通知|[説说]明|案[内內]|[連连][絡络]|[記记][載载]|明[記记示]|印刷|表[示記记])")
# An inflected verb or a stem + の can modify a later argument
# (書き直した手紙を, 書きかけの手紙を). Preserve quoted labels on tickets.
_REPORT_MODIFIER = re.compile(r"(?:(?:[書书聞闻](?!こえ)(?=[いかきくけこ])|[言云](?=[っういえわ])|[伝传](?=え))(?:[きけえいわ][一-龯々]{1,2})?|(?:[説说]明|案[内內]|印刷|通知)(?=[しさす]))[ぁ-ゖ]*[たるいうくだすむぶつぬの](?!(?:[紙纸票券札]|切符|[記记][載载]|[時时]刻表|[予预]定表|チケット| *ticket(?![A-Za-z])|こと[がはも]?(?:あ[るりっ]|な[いくか])))(?:[一-龯々ァ-ヺ]|[ 　]*[A-Za-z]|こと|もの|ところ|とおり|はなし)")
_MODIFIED_ARGUMENT = re.compile(r"(?:を|で|に|へ|が|から).")
# The message or subject of a later report can be explicit, as in
# 入院したと聞いた, 入院の知らせ or 仕事が決まった.
_OTHER_QUOTE = re.compile(r"[たるいうくだすむぶつぬ](?:と(?:いう|いった|の)?|って(?:いう)?)")
# とき gives a time. 確認すると can be a condition before a finding,
# or the content of a promise before と妻に伝えた.
_REPORT_TIME = re.compile(r"[たるいうくだすむぶつぬ]と(?:き(?!ちんと)|ころ|こ(?=[でになはがをへだ])|たん|おり|同[時时]|ともに)")
_CONSULTATION = re.compile(r"(?:[見见み]る|[読读よ]む|[聞闻き]く|[調调]べる|[確确][認认]する|[問问]い合わ(?:せる|す)|[検检]索する|[予预][約约]する|[開开]く|[尋寻]ねる|[見见]直す|[読读]み返す|(?:チェック|[Cc]heck *)する)と\Z")
# Only a direct modifier refers back: そう聞こえた, not 楽しそうな声が聞こえた.
_RESPONSE = re.compile(r"(?:そう|その(?:ように|(?:通り|とおり)に?))(?:[はも]|と(?:しか)?|しか|だと)?\Z")
_OBSERVATION = re.compile(r"(?:知[っりる]|知らされ|[書书](?:いてあ|かれ)|[記记][載载]|明[記记示]|印刷|表[示記记]|(?:[説说]明|案[内內]|通知)され|[言云]われ|[伝传]えられ|教えられ)")
_WRITTEN_CONTENT = re.compile(r"(?:[がを]|[一-龯々ァ-ヺーA-Za-z][ 　]*も)(?:[ぁ-ゖ]+[くりと]|[一-龯々]+に)?\Z")
_WRITING_SURFACE = re.compile(r"[一-龯々ァ-ヺーA-Za-z][ 　]*に[はも]?(?:[ぁ-ゖ]+[くりと]|[一-龯々]+に)?\Z")
_SERVICE_TOPIC = re.compile(r"(?:列[車车]|[電电][車车]|新[幹干][線线]|特急|急行|夜行|便|[飛飞]行[機机]|客船|[連连][絡络]船|バス|フェリー|[Tt]rain|[Ff]light|[Ff]erry|[Bb]us)(?:[*][*])?[ 　]*(?:[はがも]|って|なら)[^はがもを、,，。．.!！?？…「」『』：:；;\r\n]{0,32}から[ 　]*翌日\Z")
_SCHEDULE_SOURCE = re.compile(r"(?:[時时]刻表|[予预][約约](?:票|表|[画畫]面|サイト|[確确][認认])|切符|[乗乘](?:[車车]券|船券)|搭[乗乘]券|航空券|チケット|[Tt]icket|[Tt]imetable)(?:[ 　]*(?:に|では?|には?))")
_LEARN_SCHEDULE = re.compile(r"(?:教え|教わ|おそわ|(?:[分判]か?|わか)[っりるれら]|把握|判明|[確确][認认]|[気气][付づ]|[聞闻]かされ|[聞闻]き取|知らされ|[調调]べ|[確确]かめ|[聞闻訊]いた)")
_WRITTEN_OBJECT = re.compile(r"^(?:こと|事)を")
_TASK_ACTION = re.compile(r"[実实](?:行|[践踐]|施|[現现])|[試试][さしすせそ]|ため[さしすせそ]|や(?:り(?:遂げ|とげ|切|き[るっりら]|直|なお|抜|ぬ|通|終|尽|始|続|まく)|って(?:のけ|み[るたて]))|こな[さしすせそ]|(?:おこな|行な)[いうえおっわ]|行[いうえおわ]|果た[さしすせそ]|守[っりるられろ]|片[付づ]|成し遂げ|[達达]成")
_TASK_MANNER = re.compile(r"(?:[時时][間间]|手間|日数|力|心|[声聲]|息|手|精力|気|[全総总]力|[費费]用|[金銭钱]|努力|期間|労力|労|注意)を(?:[掛か]け|[合あ]わせ|[込こ]め|[使つか]っ|(?:注|そそ)い|[尽盡]くし|集中し|払っ|費やし|惜しまず|割い)")
_TASK_OTHER = re.compile(r"(?:や(?:[りるられろ]|っ(?!ぱ|と(?![くいけこ])))|行っ|済ま[せさしす]|終[わえ])")
_AFTER_CHECK = re.compile(r"(?:てから|た(?:上|うえ)で|(?:[後后]|あと)で|ながら|つつ|たら|しだい|次第|て(?:から)?すぐに)(?:全て|すべて|(?:一|ひと)つずつ|全部|[順顺]番に|[順顺]に|[予预]定(?:通り|どおり)に?|慎重に|丁寧に)*\Z")
_CHECK_ACTION = re.compile(r"(?:[読读よ]み|[読读よ]ん|[見见]せ|[見见み](?:て|に|$)|[確确]かめ|たしかめ|[調调]べ|しらべ|[聞闻訊き書书]き|[伝传]え|知らせ|[言云]い|教え|[尋寻]ね|[問问]い合|受け取|覚え|[見见]直|送っ|依[頼賴]|(?:貰|もら)いに|ために)")
_WRITTEN_FACT = re.compile(r"(?:こと(?!ば)|事(?=[がをにはでも])|の(?=[がをにはでも])|(?:通り|とおり|どおり)(?=$|[だよね]|な[のん]|で(?:す(?=$|[かがけしとねよわっも])|し[たょて]|あ[るりっ]|は[なあ]|ござい)))")
_WRITTEN_NOUN = re.compile(r"(?:[一-龯々ァ-ヺー]|[ 　]*[A-Za-z]|みち|ところ|もの|お店|とおり).*?(?:を|に|へ|で(?!す(?=$|[かがけしとねよわっも])|し[たょ]|あ[るりっ]|ござい)|が|から|まで).")
_INSCRIPTION = re.compile(r"([書书](?:いて(?:ある|あった|ありま[すし])|かれて(?:いる|いた|る|た|いま[すし]|お[りっ]))(?!住所|名前|(?:[電电][話话])?番[号號]))|[書书](?:いた|かれた)|(?:[記记][載载]|明[記记示]|印刷|表[示記记])(?:し|され)(?:た|て(?:い[るた]|あ[るっ]た?))")
_HEARING = re.compile(r"[聞闻]こえ")
_SPOKEN_NOTICE = re.compile(r"(?:アナウンス|[Aa]nnouncement *|放送|(?:[駅驿]|[発发][車车]|[車车][内內])案[内內])[がはも]")
_SOUND_SUBJECT = re.compile(r"(?:.が|(?:[声聲音歌曲笛鐘鈴]|こえ|おと|さえずり|鳴き声|メロディー|サイレン|音[楽乐]|[Mm]usic *)(?:だけ)?[はも])")
_REPORT_SOURCE = re.compile(r"(?:通知|[報报]告(?:[書书])?|[連连][絡络]|知らせ)(?:には?|では?|から|によ(?:る|れば|って)|を(?:[読读]ん|見て|[確确][認认]して|チェックして)|を(?:[聞闻]いて|受けて)(?:初めて|ようやく|やっと)?(?:知|分か|わか|気[付づ]))")
_REPORT_CONTENT = re.compile(r"(?<!から)(?<!まで)の(?:知らせ|[連连][絡络]|通知|[報报]告)(?:が(?:届|来|あ[るっ]|入|あった)|を(?:受け|貰|もら|得|聞|知))|[がはも](?:ようやく|やっと|正式に|無事に|ついに)?[決决]ま|(?:知らせ|[連连][絡络]|通知)を(?:受け|聞い)て(?:すぐ(?:に)?|慌てて|急いで)?引き[返戻]")


def _performs_task(after: str) -> bool:
    """Tell doing what was written from checking a fact written on a ticket."""
    obj = _WRITTEN_OBJECT.match(after)
    if not obj:
        return False
    # Ignore an adverbial phrase like 時間をかけて. A second, unrelated
    # object (買い物を済ませた) cannot establish what happened to こと.
    body = _TASK_MANNER.sub("", after[obj.end():]).split("を", 1)[0]
    # The action governs its own auxiliaries in 実行し終えた, 試しに行った
    # and 読んでやり遂げた. A later destination cannot change this.
    if _TASK_ACTION.search(body):
        return True
    action = _TASK_OTHER.search(body)
    if not action:
        return False
    before = body[:action.start()]
    if _AFTER_CHECK.search(before):
        return True
    return not (_TIME_CHECK.search(before) or _REPORT_VERB.search(before)
                or _CHECK_ACTION.search(before))


def _report_reading(tail: str, service: bool) -> bool | None:
    """True for a new action, False for a quoted timetable, None without evidence."""
    # In 入院したと家族から聞いた, 家族 is the source of another
    # explicit message. 昨日の通知に書いてあった only gives a source.
    # Mask temporal と for quote detection, keeping offsets in the
    # original clause for expressions like 書いてあるとおり.
    content = _REPORT_TIME.sub(lambda m: " " * len(m[0]), tail)
    quote = _OTHER_QUOTE.search(content)
    # 書いてある describes the preceding label on any medium, unless
    # a separate quote supplies its content first (入院したと書いてある).
    inscription = _INSCRIPTION.search(tail)
    if inscription and (not quote or inscription.start() < quote.start()):
        # 住所が書いてあるメモ names the content first. 地図に書いて
        # ある道を進む gives the surface first and the content after it.
        before = tail[:inscription.start()]
        # ことを確認 and 通りです refer back to what was written.
        # In 地図に書いてある通りに進んだ a new action follows.
        if _WRITTEN_FACT.match(tail, inscription.end()):
            if _RESPONSE.search(before):
                return False
            if _WRITTEN_CONTENT.search(before):
                return True
            if service or _SCHEDULE_SOURCE.search(before):
                return False
            return _performs_task(tail[inscription.end():])
        if (not _RESPONSE.search(before) and _WRITTEN_NOUN.match(tail, inscription.end())
                and (_WRITTEN_CONTENT.search(before)
                     or (_WRITING_SURFACE.search(before) and not _REPORT_SOURCE.search(before)))):
            return True
        if inscription[1]:
            return False
    predicate = quote and _REPORT_VERB.search(content, quote.end())
    if quote and predicate:
        # そう言われた after an inquiry refers back to the timetable.
        # 予約すると妻に伝えた reports a separate decision.
        consultation = _CONSULTATION.search(content, 0, quote.end())
        if ((consultation or _REPORT_TIME.search(tail))
                and _RESPONSE.search(content, 0, predicate.start())):
            return False
        return not (consultation and _OBSERVATION.search(content, predicate.start()))
    if _REPORT_SOURCE.search(tail):
        return None
    if _REPORT_CONTENT.search(tail):
        return True
    modifier = _REPORT_MODIFIER.search(tail)
    if modifier and _MODIFIED_ARGUMENT.search(tail, modifier.end()):
        return True
    # The caller has isolated a clause. Split at the particle, not at a
    # character limit that can fall inside a rendered English object.
    obj, _, rest = tail.rpartition("を")
    if not obj:
        return None
    predicate = _REPORT_VERB.search(rest)
    if not predicate:
        return None
    gap = re.sub(r"初めて|はじめて", "", rest[:predicate.start()])
    if _REPORT_TIME.search(gap) or _OTHER_QUOTE.search(gap):
        return None
    # もう一度 is an adverb, not an attributive verb ending in う.
    if (_INTERVENING_ACTION.search(gap)
            or _LOCATION_MODIFIER.search(re.sub(r"もう(?=[一少1１])", "", gap))):
        return None
    return True


def _is_departure(text: str, pos: int) -> bool:
    if not text.startswith("発って", pos):
        return bool(_DEPARTURE.match(text, pos))
    # 家を翌日発って and a subsequent journey are evidence of 発つ.
    # A pause alone also occurs after a quoted timetable suffix.
    # Work on a local clause only. English loans, their padding and bold
    # markers must not push a reporting verb beyond a character limit.
    pause = _REPORT_PAUSE.match(text, pos + 3)
    start = pause.end() if pause else pos + 3
    stop = _REPORT_END.search(text, start)
    tail = text[start:stop.start() if stop else len(text)].replace("**", "").strip()
    # 家を still needs 発つ even before a noun modified by 書いた.
    # A ticket or a place already governed by 利用する is not an origin.
    origin = _DEPARTURE_POINT.search(text, max(0, pos - 36), pos)
    if origin and _LOCATION_MODIFIER.search(text, origin.start(), pos - len("翌日")):
        origin = None
    place = _LOCATION_OBJECT.search(text, max(0, pos - 48), pos)
    leaving = place and ((origin and origin[0] == place[1] + place[2] + "翌日") or (
        _MANNER_END.search(place[2]) and not _INTERVENING_ACTION.search(place[2])
        and not _LOCATION_MODIFIER.search(place[2])))
    if leaving and place[1] == "を":
        return True
    if _SCHEDULE_QUESTION.match(tail):
        return False
    query = _DEPARTURE_QUERY.match(tail)
    if query:
        # Let any route or train name precede the case particle. An
        # indirect question ends at か, before the means of asking.
        rest = tail[query.end():]
        name = stop and _RIDE_NAME.match(text, stop.start())
        if name:
            # A quoted service name with a following particle is a noun,
            # not a new utterance. Stop again at the next clause boundary.
            end = _REPORT_END.search(text, name.end())
            rest += "車" + text[name.end():end.start() if end else len(text)]
        case = _RIDE_CASE.search(rest, 1)
        action = case and _RIDE_ACTION.search(rest, case.end())
        if not case or not action:
            return False
        if _INDIRECT_TIME.match(rest):
            # Only a name like かがやき can use this か as part of the
            # noun. Adverbs after interrogative か belong to the inquiry.
            if (not _KANA_SERVICE.match(rest, 0, case.start())
                    or _TIME_CHECK.search(rest, 0, action.start())):
                return False
    # 聞こえないほど marks degree. Keep whatever it modifies, e.g.
    # 疲れた or 小さな声で言った, for all remaining predicate checks.
    tail = _SENTENCE_ADVERB.sub("", _REPORT_DEGREE.sub("", tail))
    service = bool(_SERVICE_TOPIC.search(text, max(0, pos - 56), pos))
    if leaving or service:
        reading = _report_reading(tail, service)
        if reading is not None:
            return reading
    # With a train or flight as topic, 駅に着いて知った dates the
    # discovery, not a second leg of the service's journey.
    if service and (_REPORT_VERB.search(tail) or _SCHEDULE_REPORT.search(tail)
                    or _LEARN_SCHEDULE.search(tail)):
        return False
    if _QUOTED_LABEL.match(tail):
        return False
    if leaving and _AFTER_LEAVING.match(tail):
        return True
    # A trip to ask about the timetable is not the trip it describes.
    # A separate object such as 道を聞きに行く was handled above.
    report = _REPORT_VERB.search(tail)
    if report and _NI_PURPOSE.match(tail, report.end()):
        return False
    if _DEPARTURE.match(text, pos):
        return True
    # A later report or letter can be a separate action after leaving.
    # から alone can instead identify where a schedule was announced.
    if origin and origin[1] == "を":
        return True
    if _SCHEDULE_REPORT.search(tail):
        return False
    # 聞こえる is intransitive. A stated sound (鳥の声が聞こえた)
    # supplies its own subject. Otherwise the quoted label can be heard.
    hearing = _HEARING.search(tail)
    if hearing and (_RESPONSE.search(tail, 0, hearing.start())
                    or not _SOUND_SUBJECT.search(tail, 0, hearing.start())
                    or _SPOKEN_NOTICE.search(tail, 0, hearing.start())):
        return False
    return bool(origin or _JOURNEY.match(tail) or _JOURNEY_ACTION.match(tail))


# 書く can modify an arbitrary noun. After the known verb endings,
# keep independent words starting with く intact. Only 書く needs the
# short noun + particle guard. 長く already checks the following predicate
# and まもった must stay whole in 長くまもった.
_KU_WORD_BOUNDARY = (
    r"く(?!っ?そ(?!う(?:だ|で|な|$|[^ぁ-ゖ])|の[日時場]|んな|れ|こ)|(?:[たするいね]|しゃ)?っと|る|れ|う(?:こう|はく|き|かん|ふく|そう|らん|しょ|せき|どう|ちゅう|しつ)|み(?:あい|たて|こ[まみむめもん]|あわ|なお)|ろ(?:[いく]|かっ|けれ)|じ(?:$|[^ぁ-ゖ]|[にをがでとはのも]|びき|ら|け|く|い[たて])|だ(?:さ|ら[なぬん]|け[たるて])|まな[くいかけ]|ら[いべぶしすさせそっやく]|わ[しえ]"
    r"|や[しむまみめもん]|す(?:り|くす|っと|ぐ[らりるれろっ]|ぶ[らりるれろっ])|しゃ(?:み|くしゃ)|っ[つき]|いしん|ふう|た(?:ば|び|くた)|ず[れさしすせそ]|び[をがにな]"
    r"|ち[をがにこ]|も[りる]|ろう|つ(?:ろ|が|を|下|した|ひも)|よくよ|ちびる|り(?:かえ|返|すま|あ|ぬ[かきくけこい]|[こ込][まみむめもん])|さ(?:[いく]|かっ|けれ|そう"
    r"|さ[がはをの])|せ(?:に|が|を)|ぐ(?:[らりるれろっ]|も[らりるれろっ])|ば[らりるれろっ]|わず|もくも|ね(?:くね|[らりるれろっ])|らくら"
    r"|(?:ぼ|す|も|や|るし|る|やし)[まみむめもん]|も[らりるれろっ]|さ[らりるれろっ]|じけ|だ[かきくけこい]|ち[ずづ]さ[まみむめもん]|く(?:[らるれろっ]|り(?!かえ|返))|っ(?:つ|てかか)|ち[づず]け|ず[さしすせそ]|べつ|ぎ(?:[りるれらっ]|づけ|ぬき|$|[^ぁ-ゖ]|[がはにもをのでと])|ど(?:[いく]|かっ|さ)|だもの|ずかご|せもの|つ[をにはで]|ち(?:ぐせ|こみ|づけ|もと|ぶえ|ょう(?!ど(?!う))|あたり)|わばら|ら[がだ]|いちが|いこ[まみむめもん]|ろ[がはをに]|ろず[まみむめもん]|やくしょ|なん|じょう)"
)
# 書いちゃ can contract 書いては before an open-ended predicate. Protect
# independent いちゃ words instead of limiting which predicates follow it.
# 書いちまい needs a verb ending to distinguish the counter 一枚.
_WRITE_CONTRACTION = (
    r"ち(?:ゃ(?!も[んン]|いちゃ|つ[かきくけこい])"
    r"|ま(?:[うえおわっ]|い(?=ま[すしせ]|た[いくかけ]|そう|つつ|な(?:がら|さい|よ|(?=$|[^ぁ-ゖ])))))"
)
REVIEW_PREDICATE_RE = re.compile(
    # Keep reduplicated words like くどくど and きらきら intact.
    r"(?![長書表外]([きくしす][ぁ-ゖ]{1,2})\1)(?:"
    # き and け can take another verb or auxiliary, as in 書き終わる and 書けそう.
    rf"書(?!{_DOCUMENT_FOLLOWER})(?:い(?:た(?!ずら|わ(?:り(?!に|じゃ|では)|[るれろっ]|ら[なずれせぬん])|たまれ|まし[いくかけさ]|し(?:かた|方)(?:[な無のがもは]|ありま)|いけ(?=$|[^ぁ-ゖ]|[なでさに]|だ(?!さん|くん|ちゃん|氏)|そう)|み(?:[がをはにのもで]|止め|どめ|どころ|具合|ひどい|やす[いくかけ])|んでい[るたま]|る(?:ところ|とこ|[所処]|まで)|って(?:普通|元[気气]|[簡简][単单]|平[気气]|正常|平[穏稳]|良好|健康|健全|[顺順][調调当]|平凡|平和|平易|真面目|[単单][純纯]|明快|冷静|[静靜]か|まじめ|ふつう|げんき|シンプル))|て(?!も(?:た|立)っても)|{_TE_OKU}|と(?:っ[たて]|る{_PLAIN_END}|ら[んな]|りま[しすせ]|き(?=$|[^ぁ-ゖ]))|{_WRITE_CONTRACTION})|{_WRITE_I}{_I_END}|け{_GODAN_E_END}|く{_PLAIN_END}|く([ぁ-ゖ]{{2,4}})\2(?=の|まで|に|だ|で|を|$|[^ぁ-ゖ])|(?!く[ぎじしまみもりきちびつずさせぼにす](?:[のがへをにはもで]|と(?=$|[^ぁ-ゖ]))){_KU_WORD_BOUNDARY}"
    r"(?=(?![ぁぃぅぇぉゃゅょゎっん])[ぁ-ゖ]{2,18}(?:$|[^ぁ-ゖ]|[をへにのがではもと]|から|より|まで|しか|だけ|って))"
    rf"|か{_GODAN_A}|こ{_VOLITIONAL_END})"
    rf"|(?:外|表わ?|費や(?!す(?:[いくまみむめもん]|か[っろ]|けれ|さ|そう|すぎ|過ぎ)))(?:す{_PLAIN_END}|し(?!か(?!け)|っ|ばらく|ま[いうえおわっ]|ん|たに[置入あお])(?:[たて]|ち[ゃま]|と[いくかけこき]|{_I_END})|せ{_GODAN_E_END}|さ{_GODAN_A}|そ{_VOLITIONAL_END})"
    # Check 長ける and the adjective 長い before accepting a title. いらしたら, くわしい
    # and そう言う are separate words after 審査員長.
    rf"|長(?:け(?:る|た(?!違|ちが)|て|れ(?:そう|る)|ず|ぬ|ま[すしせ]|な[いくかけが]|そ[うっ]|させ|られ|よう|ち[ゃま]|過ぎ|すぎ|[、,，])|っ?たらし(?:[いくさ]|か[っろ]|けれ|すぎ|そう|げ|過ぎ)|らく(?![にだでな]|ちん|し[たて]|す[るれ])|(?!くん){_KU_WORD_BOUNDARY}(?=$|[^ぁ-ゖ]|[ても]|は|な[いくかけさ]|じっ|ありま|[おご御](?=[一-龯々ぁ-ゖ])|にわた|{_LENGTH_ADVERB}|{_LENGTH_PREDICATE})"
    r"|い(?=$|[^ぁ-ゖ]|あいだ|こと|まま|はず|じゃ[んな]|らし[いくかけ]|で[すし]|[ねぞ]|よ(?=$|[^ぁ-ゖ]|ね|な)"
    r"|な(?=$|[^ぁ-ゖ]|[あぁのん])|ん[でだじ]|か(?=$|[^ぁ-ゖ]|[らも]|な(?:あ|ぁ|$|[^ぁ-ゖ]))|けど|けれど"
    r"|の(?:で|に|が|は|$|[^ぁ-ゖ])|と(?:思|おも)|って(?=$|[^ぁ-ゖ]|[さね])|し(?=$|[。．、.!?！？…」』]))"
    r"|そう(?=$|[。．、.!?！？…」』]|だ|で[すし]|な(?:ので|のに|ら|$|[^ぁ-ゖ]))"
    r"|か(?:っ[たて]|ろう)|ければ|すぎ|過ぎ|[さめ](?=[はがをでにもの]))"
    rf"|会(?:う{_PLAIN_END}|っ(?:た|{_TE_VERB}|ち[ゃま]|と[いくかけこき])|わ{_GODAN_A}|え{_GODAN_E_END}|お{_VOLITIONAL_END}|い(?:ま(?:す(?!ぐ|ます)|し[たてょ]|せん)|た[いくかけ]|な[がさ]|に[行来いき]))"
    rf"|後(?:ろ(?!く[になで]|う[かそ])|れ(?=$|[^ぁ-ゖ]|[たてるずぬろ]|ま[すしせ]|な[いくけか]|られ|れば|よう|そう|すぎ|ち[ゃま]))|{_COUNT_VERB}|(?:外|表わ?)れ|代(?:わ[らりるれろっ]|え)|上(?:が[らりるれろっ]|げ))"
)
REVIEW_PREDICATE_STEMS = {"長": "なが", "数": "かぞ", "書": "か", "外": "はず", "表": "あらわ", "代": "か", "上": "あ", "費": "つい", "発": "た", "率": "ひき", "量": "はか", "会": "あ", "後": "うし"}

# A preceding noun (出発時刻) binds 時刻 even before みました or まず.
# Otherwise keep とき + きざむ in その時刻みねぎ and その時刻んじゃう.
CARVE_RE = re.compile(r"(?<![一-龯々ァ-ヺーA-Za-z０-９0-9）)\]])(?<![一-龯々]の)[時时]刻(?!もっか[いぃ]|もう(?:かなり|[、,，]|とっく)|まず(?:は|[一-龯々])|めちゃ(?:くちゃ|めちゃ))(?=む|ん(?:[だで]|じ[ゃま]|ど[いかきくけこ])|み(?!んな|な(?:さ[まん]|様)|て|る|せ[てたる]|え[てたる]|た(?:い(?:な|に|だ|です)|(?=$|[^ぁ-ゖ]|[のよね]|か(?!っ|ろ)))|よう)|ま(?:[ずれせぬん]|な[いくかけき])|め(?=$|[たてるろばずぬよねな]|ま[すしせ]|そ[うっ]|られ|ち[ゃま]|[、,，。．.!！?？…」』])|も(?:っ(?=か|$|[、,，。．.!！?？…」』])|う(?=$|[かよねぜ、,，。．.!！?？…」』]|と(?!っく))))")

# Native 食べる, 食う, 食らう and 食む after a time of day. Match the
# inflection, not a bare ら or ま, to preserve 夜食らしい and 昼食まで.
MEAL_VERB_RE = re.compile(
    r"[朝昼夕夜]食(?=べ|ら?(?:[うわえ]|い(?!かが)|おう|っ[たちと]|って(?!何|なに))"
    r"|む|ん[だで]|ま[なずされ]|み(?:ながら|ま[すしせ])|め[ばる])"
)

# 1-kanji Sino-Japanese stems that take -じる / -ずる / -する as on'yomi verbs
_ONE_KANJI_ONYOMI_VERB_STEMS: dict[str, tuple[str, str]] = {
    "信": ("信", "xìn"),
    "感": ("感", "gǎn"),
    "案": ("案", "àn"),
    "論": ("论", "lùn"),
    "演": ("演", "yǎn"),
    "禁": ("禁", "jìn"),
    "通": ("通", "tōng"),
    "応": ("应", "yìng"),
    "生": ("生", "shēng"),
    "命": ("命", "mìng"),
    "訳": ("译", "yì"),
    "関": ("关", "guān"),
    "対": ("对", "duì"),
    "属": ("属", "shǔ"),
    "達": ("达", "dá"),
    "要": ("要", "yào"),
    "愛": ("爱", "ài"),
    "略": ("略", "lüè"),
    "察": ("察", "chá"),
    "発": ("发", "fā"),
    "接": ("接", "jiē"),
    "化": ("化", "huà"),
    "題": ("题", "tí"),
}

# Distinguish s-row godan inflections (通す) from the on'yomi verb 通じる.
_KUN_S_STEMS = {"話": "はな", "通": "とお", "手渡": "てわた"}


def has_s_verb_ending(text: str, start: int) -> bool:
    """Keep nominal しか and さえ, but recognize continuations such as 話しかけた."""
    if text.startswith(("しかけ", "しかか"), start):
        return True
    if text.startswith(("しか", "さえ"), start):
        return False
    return text.startswith(("さ", "し", "す", "せ", "そう"), start)



_ONYOMI_VERB_ENDINGS = (
    "じる", "じて", "じた", "じない", "じます", "じられ", "じさせ", "じよう", "じれ",
    "ずる", "じて", "じた", "ぜず",
    "する", "して", "した", "しない", "します", "され", "させ", "しよう", "すれば", "せず", "す",
)

# Hiragana that commonly follow bare nouns/kango (particles, copula, suru, na-adj)
_GRAMMAR_FOLLOWERS = (
    "は", "が", "を", "に", "で", "と", "も", "の", "へ", "や", "か", "ね", "よ", "な", "だ",
    "です", "ます", "する", "して", "した", "しない", "します", "され", "させ", "でき", "すれば",
    "じゃ", "では", "から", "まで", "より", "けど", "けれど", "ので", "のに", "って", "だけ",
    "しか", "さえ", "ほど", "など", "なら", "かも", "かな", "じゃん", "たい", "そう", "っぽい", "ごと",
)

# Only after a known noun. Ambiguous 額 (ひたい) and 数 (かず) require a
# whole-word entry such as 審査員数. An adverb can precede a native noun.
_ON_SUFFIXES = "料費用制式権室部課法別分"

# Foreign ateji kanji that correspond to katakana loanwords
_FOREIGN_ATEJI: dict[str, tuple[str, str]] = {
    "珈琲": ("coffee", "Ateji kanji for コーヒー (coffee)"),
    "煙草": ("tobacco", "Ateji kanji for タバコ (tobacco)"),
    "倶楽部": ("club", "Ateji kanji for クラブ (club)"),
    "硝子": ("glass", "Ateji kanji for ガラス (glass)"),
    "麦酒": ("beer", "Ateji kanji for ビール (beer)"),
}


def _is_kanji(ch: str) -> bool:
    return bool(_KANJI_RE.match(ch))


def _is_hira(ch: str) -> bool:
    return bool(_HIRA_RE.match(ch))


def _is_katakana_onomatopoeia(run: str) -> bool:
    """Heuristic for unseen Japanese katakana onomatopoeia (ABAB, AッBリ, etc.)."""
    n = len(run)
    if n == 4 and run[:2] == run[2:]:
        return True
    if n == 6 and run[:3] == run[3:]:
        return True
    if n == 4 and run[1] == "ッ" and run[3] in ("リ", "ト"):
        return True
    if n == 3 and run[1] == "ッ" and run[2] == "ト":
        return True
    return False


def _starts_with_grammar_follower(text: str, start: int) -> bool:
    if start == len(text) or not _is_hira(text[start]):
        return True
    # Reject verb okurigana sequences that happen to start with a particle character (e.g. 下がった, 変わった)
    okurigana = (
        "がった", "がって", "がる", "がり", "がらない", "がります", "がれ",
        "かった", "かって", "かる", "かり",
        "なった", "なって", "なる", "なり", "ならない", "なります",
        "まった", "まって", "まる", "まり",
        "わった", "わって", "わる", "わり",
        "った", "って", "てい", "てる",
    )
    return not text.startswith(okurigana, start) and text.startswith(_GRAMMAR_FOLLOWERS, start)


def _partition_katakana(run: str, words: dict[str, dict[str, Any]], max_len: int) -> list[str] | None:
    """Partition a compound katakana run completely into >=2 lexicon entries."""
    n = len(run)
    # Store a predecessor per prefix, not a copy of the entire split.
    counts = [n + 1] * (n + 1)
    previous = [-1] * (n + 1)
    counts[0] = 0
    for i in range(n):
        if counts[i] > n:
            continue
        for j in range(i + 2, min(n, i + max_len) + 1):
            if counts[i] + 1 < counts[j] and run[i:j] in words:
                counts[j] = counts[i] + 1
                previous[j] = i
    if previous[n] <= 0:  # No complete split or the whole run is a single word.
        return None

    pieces: list[str] = []
    end = n
    while end:
        start = previous[end]
        pieces.append(run[start:end])
        end = start
    pieces.reverse()
    return pieces


def _make_katakana_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    origin = entry.get("origin", "en")
    if entry.get("keep_ja_in_strict"):
        return Token(
            surface=surface,
            stratum=Stratum.JA_KATA_NATIVE,
            output=surface,
            reading_ja=surface,
            note=entry.get("note", ""),
        )
    if options.wasei == "literal" and entry.get("literal_en"):
        en = entry["literal_en"]
    else:
        en = entry["en"]
    stratum = Stratum.EN_WASEI if origin != "en" else Stratum.EN_KATAKANA
    note = entry.get("note", "")
    if origin not in ("en", "wasei") and not note:
        note = f"Non-English katakana loanword ({origin}) mapped to English"
    elif origin == "wasei" and not note:
        note = "Wasei-eigo / Japanese abbreviation"
    return Token(
        surface=surface,
        stratum=stratum,
        output=en,
        reading_ja=surface,
        en=en,
        note=note,
    )


def segment_katakana(match: re.Match[str], lex: Lexicon, opts: ConvertOptions) -> list[Token]:
    """Resolve one whole run for both conversion and linting, never a partial prefix."""
    run = match.group()
    # Some native expressions include trailing hiragana, e.g. サクッと.
    for extra in (2, 1, 0):
        word = match.string[match.start() : match.end() + extra]
        if word in lex.katakana_keep_ja:
            return [Token(
                surface=word,
                stratum=Stratum.JA_KATA_NATIVE,
                output=word,
                reading_ja=word,
                note=lex.katakana_keep_ja[word].get("note", "Katakana native Japanese"),
            )]

    # Verb stems such as ググ are matched here. Their hiragana inflections stay Japanese.
    if run in lex.katakana_english:
        return [_make_katakana_token(run, lex.katakana_english[run], opts)]
    if _is_katakana_onomatopoeia(run) or _partition_katakana(run, lex.katakana_keep_ja, lex.max_surface_len):
        return [Token(
            surface=run,
            stratum=Stratum.JA_KATA_NATIVE,
            output=run,
            reading_ja=run,
            note="Japanese katakana expression (kept Japanese)",
            confidence="heuristic",
        )]
    pieces = _partition_katakana(run, lex.katakana_english, lex.max_surface_len)
    if pieces:
        return [_make_katakana_token(piece, lex.katakana_english[piece], opts) for piece in pieces]
    return [Token(
        surface=run,
        stratum=Stratum.EN_KATAKANA,
        output=run,
        reading_ja=run,
        note="Unresolved katakana loanword: translate to English in Agent Skill or add to lexicon",
        unresolved=True,
        confidence="heuristic",
    )]


def _make_kango_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    zh_simp = entry["zh_simp"]
    out = zh_simp if options.script == "simplified" else surface
    return Token(
        surface=surface,
        stratum=Stratum.ZH_ONYOMI,
        output=out,
        reading_ja=entry.get("reading", ""),
        pinyin=entry["pinyin"],
        zh_simp=zh_simp,
        note=entry.get("note", ""),
    )


def _make_false_friend_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    if options.false_friends == "semantic":
        zh = entry["semantic_zh"]
        pinyin = entry["semantic_pinyin"]
        out = zh
        note = f"False friend (semantic mode): JP '{entry['jp_meaning_en']}' -> {zh} (literal on'yomi: {entry['literal_zh']})"
    else:
        zh = entry["literal_zh"]
        pinyin = entry["literal_pinyin"]
        out = zh if options.script == "simplified" else surface
        note = f"False friend (literal on'yomi): JP means '{entry['jp_meaning_en']}' ({entry['jp_meaning_zh']})"
    return Token(
        surface=surface,
        stratum=Stratum.ZH_FALSE_FRIEND,
        output=out,
        reading_ja=entry.get("reading", ""),
        pinyin=pinyin,
        zh_simp=zh,
        note=note,
    )


def make_mixed_token(surface: str, entry: dict[str, Any], options: ConvertOptions) -> Token:
    if options.mixed == "keep-ja":
        return Token(
            surface=surface,
            stratum=Stratum.JA_KUN,
            output=surface,
            reading_ja=entry.get("reading", ""),
            note=f"Mixed reading ({entry['pattern']}) kept in Japanese",
        )
    subtokens: list[Token] = []
    parts_out: list[str] = []
    pinyin_parts: list[str] = []
    literal = options.mixed == "literal-on"
    parts = entry.get("literal_parts", entry["parts"]) if literal else entry["parts"]
    for part in parts:
        # Only switch a kun part when a Mandarin reading is available.
        # Unannotated custom entries and kana like ご keep their Japanese voice.
        if part["type"] == "on" or (literal and part["type"] == "kun" and part.get("pinyin") and part.get("zh_simp")):
            zh_simp = part.get("zh_simp", part["surface"])
            py = part.get("pinyin", "")
            p_out = zh_simp if options.script == "simplified" else part["surface"]
            subtokens.append(
                Token(
                    surface=part["surface"],
                    stratum=Stratum.ZH_ONYOMI,
                    output=p_out,
                    reading_ja=part.get("reading", ""),
                    pinyin=py,
                    zh_simp=zh_simp,
                )
            )
            parts_out.append(p_out)
            if py:
                pinyin_parts.append(py)
        else:
            subtokens.append(
                Token(
                    surface=part["surface"],
                    stratum=Stratum.JA_KUN,
                    output=part["surface"],
                    reading_ja=part.get("reading", ""),
                )
            )
            parts_out.append(part["surface"])
    return Token(
        surface=surface,
        stratum=Stratum.MIXED_READING,
        output="".join(parts_out),
        reading_ja=entry.get("reading", ""),
        pinyin=" / ".join(pinyin_parts),
        note=entry.get("note", f"Mixed reading ({entry['pattern']})"),
        subtokens=subtokens,
    )


_RECIPIENT_WORDS = ("受け取り人", "受取り人", "受取人")
# A time, place or manner can intervene after を. Stop at a
# transitive action or clause break. A bare して can be how someone
# received it (安心して), not what they did with it (確認して).
# Include the full auxiliary chain after 取りに来て or 送って.
_ACTION_AUX = (
    r"(?:(?:い|くれ|あげ|もらっ|しまっ|おい|き|来|み|いただい|くださっ|貰っ|頂い)て)*"
    r"(?:[たる]|い(?:る|た(?!だ(?:い[たて]|く)))|(?:くれ|あげ|来|み)(?:[たる]|な(?:い|かった))|(?:もら|しま|貰)(?:う|った)|(?:お|いただ|頂)(?:く|いた)"
    r"|(?:き|あっ|おっ|くださっ)た|くる|くださる|い?な(?:い|かった))"
)
# Only transitive loans consume を. A manner like ドキドキしながら does not.
_OBJECT_LOAN = r"(?:コピー|スキャン|チェック|プリント(?:アウト)?|ダウンロード|アップロード|メール|ファックス|ポスト|リスト|シェア|リセット|セット|サイン|ラミネート|ペースト|[Cc]opy|[Ss]can|[Cc]heck|[Pp]rint|[Dd]ownload|[Uu]pload|[Mm]ail|FAX|fax|[Pp]ost|[Ss]hare|[Ss]ign|[Pp]aste)"
# A conditional or negative form closes the preceding object even without
# a comma (手紙を読めば / 読まずに). A potential stem alone is insufficient.
_OBJECT_CONDITION = (
    r"(?:(?:[読读よ飲呼頼包積]め|[書写聞闻開开届置]け|[持も]て|[送取破切作貼折売预預配]れ|[運选選]べ|[拾失買貰払使]え|もらえ|(?:探|渡|出|返|落と|失く|なく|通|見直)せ)ば"
    r"|(?:[読读よ飲呼頼包積]ま|[書写聞闻開开届置]か|[持も]た|[送取破切作貼折売预預配]ら|[運选選]ば|[拾失買貰払使]わ|もらわ|(?:探|渡|出|返|落と|失く|なく|通|見直)さ)(?:ず|ぬ|ない|なく|なかっ|なけれ|なきゃ|ねば)|(?:[見见み](?:せ|直せ)?|[調调]べ|しらべ|[捨舍]て|[開开]け|[閉闭]じ|預け|届け|受け|引き受け|まとめ|眺め|教え|確かめ|比べ|忘れ|入れ|集め|留め|渡せ|[読读よ]め|[書聞闻]け|取れ)(?:られ|させ)?(?:れば|な(?:い(?:で|まま|うち|なら|と)|くて|ければ|きゃ|かったら)|ず|ぬ|ねば))"
)
_PRIOR_OBJECT_ACTION = (
    r"(?:" + _OBJECT_CONDITION + r"|(?:[片両]?手|胸|腕|脇|元|参考|頼り|中心)に"
    r"|(?:失く|なく|落と|探|渡(?!しで)|出|返|差し出|通|見直)し|(?:" + _OBJECT_LOAN + r"|用意|[準准][備备]|[確确][認认]|受[領领]|送付|配送|[発发]送|[郵邮]送|手配|整理|[開开]封|受理|[処处]理|[紛纷]失|保管|[購购]入|注文|破[棄弃]|作成|[発发]行|提出|[返転转]送|返却|保存|持参|[検检][査查]|[検检][討讨]|送信|受信|依[頼赖]|管理|修正|[記记][録录]|[閲阅][覧览]|回[収收]|[発发][見见]|指定|[廃废][棄弃]|印刷|梱包|[訳译]|校正|添削|要[約约]|[编編]集|[複复][製制]|[複复][写寫]|[清下][書书]|[転转][載载]|[転转][記记])(?:し|せ[ずぬん]|す[るれ]|さ[れせ])"
    rf"|[書届開]き|[読よ]み|[持も]ち(?!帰りで|込[みん]で)|[拾貰失]い|[破送]り(?!に|忘れず)|[取と]りに(?:(?:[来き]|[行い]っ|[来こ]られ)(?:た|て{_ACTION_AUX})|[来く]る|[来こ]られる|[行い]く)(?=受け?取り)|取り(?=受け?取り|出し|除[いき]|寄せ|上げ|戻し|替え|換え|消し|返し|扱[いっ]|置き)|受け取(?:り(?!に(?:[来き]た|[行い]った|来る|くる|[行い]く)[一-龯々]+で)|っ)|渡さず|(?:届|とど)け(?=[てたるずぬ]|な[いくかけ]|ま[すしせ]|受け?取り)|(?:開|預|あ)け(?!方)|抱え|握り|見せ|捨て|見て"
    r"|(?:[送持取破買預拾貰払配使切作貼折売]|もら|おく|も)っ[たて]|[読飲呼頼包積運選盗]ん[だで]|[書聞届置開]い[たて]|受け取る|送る|渡す|受け?取り人)"
)
# Read 張り切って as a unit. Its 切って does not take 手紙を.
_RECEIVING_MANNER = r"(?:(?:[気气き手心]持ち|[気气き]もち|手渡しで|手書き|[前下]書き|[手心]配り|持ち込みで|持ち運びで|取り扱い|お届け物)|(?:[張は]り|思い|おもい|疲れ|つかれ|困り|こまり|弱り|よわり|安心し|[緊紧][張张]し)切っ[てた])"
_RECEIVED_OBJECT = re.compile(rf"を(?:{_RECEIVING_MANNER}|(?!{_RECEIVING_MANNER}|{_PRIOR_OBJECT_ACTION})[^を\s、,，。．.!！?？…「」『』：:；;])*(受(?:け?取り|取))\Z")
# In 手紙を受け取り人の優しさを知った, two objects mark separate
# actions even without a comma. The second object can have modifiers
# (人に駅までの道を聞いた). Do not look past a delivery to the recipient.
_FOCUS = r"(?:だけ|のみ|しか|すら|さえ|こそ|ばかり|まで|ぐらい|くらい|ほど|など|なんか|だって|なんて|ばっかり)"
_CASE = r"(?:から|より|として[はも]?|としたら|ならば?|だったら?|であ(?:る|った|れば|ろう)|(?:で[はも]?|じゃ)な(?:い|かった|ければ)|の|や|および|及び|または|又は|だらけ|で(?!す|し[たょ]|あ[るりっれろ]|な[いくかし]|ござ|は|も)|[にとへはもが])"
# A loan object becomes " email " or " **email** " in displayed text.
# Keep it with its particle without crossing a clause break.
_CLAUSE_TEXT = r"[^を\s、,，。．.!！?？…「」『』：:；;]+(?: +(?:\*\*)?[A-Za-z][A-Za-z0-9'’.-]*(?: +[A-Za-z][A-Za-z0-9'’.-]*)*(?:\*\*)?(?: *(?=を)| +(?=[がのはもへでにとや]|から|より)[^を\s、,，。．.!！?？…「」『』：:；;]+))?"
_NEXT_OBJECT = re.compile(rf"((?:[のにとへや]|から|より|および|及び|または|又は|{_FOCUS}){_CLAUSE_TEXT})?を(?!通[しじ]|介し|経[由て])")
# A delivery predicate needs a destination and a clause link.
# In 人の渡す手紙 or 人に送った手紙 the verb just modifies 手紙.
_DELIVERY_DESTINATION = re.compile(r"[にへで]")
_DELIVERY_NOUN = r"(?:配[達达]|配送|[発发]送|[転转]送|送付|[郵邮]送|返送)"
_DELIVERY_ICHIDAN = rf"(?:{_DELIVERY_NOUN}でき|届け(?!出)|預け(?!入れ)|とどけ|見せ|伝え|教え|知らせ|差し上げ|あげ|与え|渡せ|送れ|届けさせ)"
_DELIVERY_STEM = rf"(?:(?:手渡|渡|返|[託托]|差し出|わた(?!したち)|貸|{_DELIVERY_NOUN}|手渡し)し|[送配]り(?!状|先|主|仮名|迎え)|おくり|{_DELIVERY_ICHIDAN})"
_DELIVERY_TE = rf"(?:[送配]っ|おくっ|{_DELIVERY_STEM})"
_DELIVERY_PLAIN = rf"(?:(?:[送配]|おく)る|(?:手渡|渡|返|[託托]|差し出|わた|貸)す|(?:{_DELIVERY_NOUN}|手渡し)する|{_DELIVERY_ICHIDAN}る)"
_DELIVERY_AUX = r"(?:い(?=[たてるまな])|くれ|もら[いうえおわっ]|あげ|しま[いうえおわっ]|お[いきくかけこ]|き(?=[たてま])|来|み(?=[たてるませ])|いただ[いきくかけこ]|頂[いきくかけこ]|貰[いうえおわっ]|[ほ欲]し[いくかけ]|あ[るり]|置い|くださ[るっ]|あっ|おっ|くる|た(?=$|[^ぁ-ゖ]|ら|の|から|けど)|る(?=$|[^ぁ-ゖ]|の|から|けど))"
# In 送るはずの手紙 and 渡すがくふ the second object is still open.
_DELIVERY_LINK = (
    r"(?:ら(?!し|っ|く|い|ん)|から(?!だ[をがはのにで]|あげ|っぽ)|ので|のに|けれど|けど|なら|が(?=$|[^ぁ-ゖ]|もう|まだ|すぐ"
    r"|あと|その|また)|(?:[後后前際际時时]|直[後后前]|翌[日朝]|[場场]合)(?=$|[にはでもがとへ]|から|まで|すぐ)|(?:あと|まえ|とき"
    r"|ところ|ため|まで)(?!の|だっ)(?=$|[^ぁ-ゖ]|[にはでもがとへ]|から|すぐ)|(?:つもり|はず|よう|[予预]定)(?=$|[にで]"
    r"|だ(?:った)?(?:が|けど|から|と)|なの[でに]|だったの[でに])|(?:上|うえ)で|って|(?:こと|事|[約约]束|必要|意向|旨|の)$"
    r"|と(?=$|[一-龯々]))"
)
_DELIVERY_BREAK = re.compile(
    rf"(?:{_DELIVERY_PLAIN}|{_DELIVERY_TE}た|{_DELIVERY_ICHIDAN}な(?:い|かった)|{_DELIVERY_STEM}ま(?:す|した)){_DELIVERY_LINK}"
    rf"|{_DELIVERY_TE}て(?:{_DELIVERY_AUX}て)*(?:(?!{_DELIVERY_AUX})|{_DELIVERY_AUX}(?:た|る|ます|ました)?{_DELIVERY_LINK})"
    rf"|(?:(?:[送配]|おく)ろ|(?:手渡|渡|返|[託托]|差し出|わた|貸)そ|{_DELIVERY_ICHIDAN}よ|{_DELIVERY_NOUN}しよ)うと(?:する|した|してい[たる]){_DELIVERY_LINK}"
    rf"|{_DELIVERY_TE}ち[ゃま](?:って|(?:った|う){_DELIVERY_LINK})"
    rf"|{_DELIVERY_STEM}(?:ながら|つつ|に(?:行|い|来|き)(?:って|て|ったら|たら))"
    r"|(?:[送配]|おく)(?:れば|ろうと(?![しす])|らず|らないで)"
    r"|(?:渡|返|[託托]|差し出|わた)(?:せば|そうと(?![しす])|さず|さないで)"
    r"|(?:届け|預け|とどけ)(?:れば|ようと(?![しす])|ず|ないで)"
    rf"|[にへで]{_DELIVERY_STEM}(?=[一-龯々]{{2,}})"
)
_RECIPIENT_LABELS = ("宛", "払", "向け", "向き", "控え", "扱い", "持ち", "渡し", "選び", "限り", "届出", "無し", "有り", "代わり")
_PERSON_STEM = re.compile(_KANJI_RE.pattern + r"{1,3}(?=" + _HIRA_RE.pattern + ")")
# Require a noun-like ending AND a boundary. In 決めといて the と belongs
# to a contraction of ておいて, whereas 任せに ends the noun before に.
# Common auxiliaries continue the preceding verb, including in
# 探しにくい, 探し出す and 助け出す. Both verb classes take these endings.
# Kana だそう can also report hearsay (人助けだそうです).
# Only take the volitional だそう before a break, particle or quotation.
_COMPOUND_VERB = (
    r"(?:[出直]|起こ|なお)[さしすせそ]"
    r"|だ(?:[さすせ]|そ(?:う(?=$|[^ぁ-ゖ]|[とかよねぜぞっ])|っか)|し(?:[たて]|ま[すしせ]|に[行来]|ち[ゃま]))"
    r"|[合あ][わいうえおっ]|[上あ]げ|切[らりるれろっ]|抜[かきくけこい]|かけ|はじめ|終[わえ]|始め|続け|忘れ|すぎ|過ぎ|間違え|損ね"
)
# いく can begin a noun (いくじ) or a quantity (幾 + counter).
# Check the particle too: いくじかん is 行く + 時間, いくどころ is 行く + どころ.
_IKU_NOMINAL = (
    r"ら(?!し[いくかけさそ])|つ(?!もり)|ばく|ぶん|たの|じなし"
    r"|(?:じ|ど|にん|ねん|にち|せん|まん|おく|ひゃく)(?=$|[^ぁ-ゖ]|[をがはのにへでもとやだ]|か(?!ん)|な[らんど]|から|まで|って|しか|さえ)"
)
# Match a motion inflection, not the 行き in 行き先 or 行き詰まる.
# After に, require inflected にくい or a motion verb. A separate
# word like くわしい or いくら can follow the particle on a noun.
# The plain verb can modify another word (いくつもり, くるまで).
# Check the entire noun くるまいす before interpreting くるまい as 来る + まい.
_NI_PURPOSE = re.compile(
    r"に(?:だけ|ばかり|さえ|すら|こそ|まで|くらい|ぐらい)?(?:[はも]|でも|だって|しか|なんて)?(?:行(?:く(?!先|末|手|え|さき|すえ)|き(?=$|[、，。！？!?…ゃ]|つつ|そう|たが|はし)|け(?=$|[^ぁ-ゖ]|[よねっずぬ])|こ(?=$|[^ぁ-ゖ]))"
    r"|来(?:る|た(?!る)|て|い|ま[すしせ]|ち[ゃま]|と[くいこ]|な[いくかけきさ]|[ずぬん]|ね[えぇーば]|ら[れん]|れ[ればるたてなまそ]|よ[うっ])"
    rf"|いく(?!{_IKU_NOMINAL})|ゆく(?!え|すえ|ゆく)"
    r"|くる(?!まい[すス]|ま(?![でえい]|もなく)|し(?:[いくさまみむめもん]|か[っろ]|けれ|そう))"
    r"|きた(?!い(?:し[なてたま]|す[るれ]|さ[せれ]|を)|え|な[いくかけさ]|く[すし])|こい(?=$|[^ぁ-ゖ]|[よねなぞぜかとのんもわがけっ])"
    r"|[行いゆ](?:っ[たてちと]|き(?:ま[すしせ]|た[いくかけ]|な[がさよ])|か[なずれせぬん]|け[るたてなまばそ]|こ[うっ])"
    r"|き(?:て|ま[すしせ]|ち[ゃま]|と[くいこ]|なさい)|こ(?:な[いくかけき]|られ|れ[るたてなまそ]|ね[えぇー]|よう|ず)"
    r"|(?:(?:出|で)(?:か|掛)け|(?:駆|か)け(?:付|つ)け|出|(?:戻|もど)ってき)(?:[たてるろよずぬん]|ま[すしせ]|な[いくかけ]|られ|れ[ばる]|ち[ゃま]|と[いく])"
    r"|(?:向|む)か(?:[うえ]|い(?=$|[^ぁ-ゖ]|[たまなそ])|っ[たてちと]|お[うっ]|わ[なずせぬん])|(?:戻|もど|走|はし|帰|かえ|(?:駆|か)け[寄よ])(?:る|れ[るたてば]|っ[たてちと]|ろ[うっ]|ら[なずせぬん]|り[たまなそ])"
    r"|くれば|くんな|[くこ]ん(?=$|[^ぁ-ゖ]|[のだかじよねわけと]))"
)
# がたい is an adjective. がたいせつ and がたくさん start with a particle.
_NOUN_BOUNDARY = (
    rf"(?!{_DIFFICULTY}|がち(?![ゃゅょい])|{_TE_OKU}|{_COMPOUND_VERB})"
    r"(?=$|[^ぁ-ゖ]|[はがをにへのでだもやかと]|な(?:の|ん|ら|ど|$|[^ぁ-ゖ])"
    r"|しか|さえ|すら|こそ|って|より|まで|ば(?:かり|っか|かし)|くらい|ぐらい|です|じゃ|らし|みた[いくかけ]|みて[えぇ]|っぽ|ほど|なんて)"
)
_PERSON_NOUN_OKURI = re.compile(r"(?:[いきぎしじちびみりえけげせぜねべめれ]|[がわ][りせ]|し[いく])" + _NOUN_BOUNDARY)
# Contrastive でなしに introduces a second role, unlike 人でなしと呼ぶ.
# となり can also connect two clauses. Prefer that reading before new
# content (となり配送を待つ), even without a comma. The noun 人となり
# takes a particle, a copula or a sentence end.
_PERSON_KANA_WORD = re.compile(r"(?:となり(?!はじ|だし|のち|の(?:部屋|席|机|店|家|人|建物|窓口|駅|車|子|方|へや|せき|いえ|ひと)|(?:[にへで]|から)(?:も|は)?(?:[待居座立住並寝歩見来行動移座隠働出]|い[るたてま]|すわ|ま[つちっ]|[あお][るりっ]|[きく]た))(?=$|[ぁ-ゖ。．.!?！？…」』])|でなし(?!に[はも](?!な[らりるれろっ])|に[、，, 　]*(?:[一-龯々ァ-ヺーA-Za-z0-9](?:(?!った|した|いて|って)[ぁ-ゖ一-龯々ァ-ヺーA-Za-z0-9])*?|[ぁ-ゖ]{2,12}?)(?:[へにをがはもと]|から|まで|だ|です)))" + _NOUN_BOUNDARY)
# ごと and あたり usually distribute a quantity over recipients. Check
# what follows the counter before matching 当たり or 人当たり as a word.
_PER_RECIPIENT = re.compile(r"ごと|あたり|当た?り")
_OTHER_PEOPLES_AFFAIRS = re.compile(r"の(?:よう|様)(?:[になでだ]|$|[。、！？!?…」』])|みたい|(?:で[はも]?|じゃ)(?:な|ありま)|だ?と[はも]?(?:思|おも)|に(?:思え|感じられ)な")
_PERSONAL_MANNER = re.compile(
    r"(?:だけ|こそ)?[のがはもを]?(?:とても|すごく|あまり|かなり|たいへん|実に|特に|ずいぶん|わりと)?"
    r"(?:[良よ悪][いくかさ]|いい|わる[いくかさ]|柔らか|やわらか|穏やか|おだやか|ソフト)"
)
_PERSON_VERBAL_NOUN = {"人探し", "人さがし", "人違い", "人ちがい", "人あしらい", "人さらい", "人付き合い"}
# In なみなみと the second なみ belongs to the same adverb.
_NAMI_END = re.compile(r"だ(?=$|[^ぁ-ゖ]|[よねぞわ]|な(?!がら)|が(?![出流零落止溢こあ])|[っい]|し(?![たて]|ながら|ま[すしせ]|そう)|け|と|から|ろ|もん|そう)|(?!だ)" + _NOUN_BOUNDARY)
# A known noun like 人探し can be followed by らしい or みたい.
# Only split off the person for an actual verb form, e.g. 探しています.
_SEARCH_CONTINUATION = re.compile(r"ち[ゃま]|な(?=$|[^ぁ-ゖ])|(?:回|まわ|まく|おわ)[らりるれろっ]|(?:当|あ)て|求め|もとめ|つづけ|おえ|き[らりるれろっ]|わすれ")
# The second verb in 探しつかれた or 探し歩いた can itself be
# inflected or joined to one more verb, as in 探し歩き回った.
# Match okurigana directly after the kanji. Do not skip a noun
# suffix or read the copula in 中だった or 済みでした as an inflection.
_SEARCH_PREDICATE = re.compile(
    r"(?!中|済み|ずみ|ちゅう|ごっこ|好き|ずき|し|す[るれ]|さ[れせ]|せ[ずぬん])"
    r"(?:(?:[一-龯々]|(?:(?!だ[っろ]|で[しす]|じゃ)[ぁ-ゑん-ゖ]){1,4})(?!じゃ)[いきぎしじちびみりえけげせぜてねへべめれ])?"
    r"(?:[一-龯々]|(?:(?!だ[っろ]|で[しす]|じゃ)[ぁ-ゑん-ゖ]){1,4})"
    + _INFLECTED_END
)
_GODAN_CONTINUATION = re.compile(
    r"(?:ま[すしせ]|た(?:[いく]|か[っろ]|けれ|が[らりるれろっ])|な(?:がら|さい|よ)|つつ|そう|っぱなし"
    rf"|がち(?![ゃゅょい])|{_DIFFICULTY}|{_TE_OKU}|{_COMPOUND_VERB})"
)
# A verb can be followed by any noun (助けたあと) or a whole clause
# (助けてすぐ帰る). Only keep the activity noun before an independent
# modifier such as たくさん or てきとうに. A break, emoji or inflected
# auxiliary after て needs no special handling.
_ACTIVITY_MODIFIER = re.compile(
    r"た(?:くさん|っ(?:ぷり|た(?![れら]))|ぶん|とえば|えず|やす[いくかけ]|んに|い(?:せつ|へん|てい|がい|じに|し[たて]|そう|はん)|ま(?:に|たま|らな|らず)|びたび|しか(?:[にだでさ]|な(?!い)|め[たてる])|のし(?:い|く|そう|かっ[たて]|かろう|けれ|む|ん[でだ]))"
    r"|て(?:(?:はず|じゅん|ごたえ|つづき|すう|ほん(?!と|の)|がみ|びき|あて|かず|ま(?:ひま)?(?!もな|だ[間ま]|だ[よね])|だすけ|がかり|だて|わけ)(?=$|[^ぁ-ゖ]|[がをにへもはのでとや]|から|まで|だ(?:ね|よ|な|った|$|[^ぁ-ゖ])|って|じゃ|なの|らし)|んやわんや|んでんばらばら|んてこまい|れくさ|こ[ずづ][らりるれろっ]|まど[いうえおわっ]|こいれ|がか[らりるれろっ]|き(?:とう|とー|せつ|かく|ぱき)|い(?:ねい|きてき|ちょう)|がる|ぎわ|っ(?:とりばや|きり)|さぐり|つだ[いうえおわっ])"
)
# After an e-stem, require evidence of an ichidan verb (助けて, まねた).
# A particle, copula or する can follow the noun 人助け or 人まね.
_ICHIDAN_CONTINUATION = re.compile(
    r"(?:[るれろずぬん]|ま[すしせ]|な(?:い|く|かっ|け|きゃ|がら|さい|よ)|ね[ばえぇ]|られ|らん|させ|よう|よっ|そう"
    rf"|ちゃ|ちま|{_TE_OKU}|{_DIFFICULTY}|{_COMPOUND_VERB})"
)
_ADJECTIVE_END = re.compile(r"く|か[っろ]|けれ|さ|そう|すぎ|過ぎ|げ|が[らりるれろっ]|め|[！!？?…]")


def _person_adjective_reading(word: str, text: str, end: int, lex: Lexicon) -> str:
    """Recover the い form of a native adjective like 人恋しく or 人懐っこかった."""
    if not word.endswith(("し", "こ")) or not _ADJECTIVE_END.match(text, end):
        return ""
    entry = lex.jukujikun_kun.get(word + "い")
    return entry.get("reading", "").removesuffix("い") if entry else ""


# Sentence-final だそうよ, とかな and とかねえ can follow the noun or the verb.
_AMBIGUOUS_HELP_END = re.compile(r"(?:だそう(?=$|[^ぁ-ゖ]|[よね])|とか(?:な|ね[えぇー]+)(?=$|[^ぁ-ゖ]))")
# A relative clause, adjective or の can pick out the person to rescue.
# In それは彼の人助けだそうよ the noun is the reported predicate.
_PERSON_OBJECT = re.compile(r"(?:[のないうくぐすつぬぶむるた]|[いん]だ)\Z")
# A direct reference to a person takes precedence over a remote topic.
_PERSON_REFERENCE = re.compile(r"(?:[こそあど]の|目の前の|にい[るた])\Z")
# Group 1 opens a topic. Skip 遠くから and fixed expressions like ならでは in group 2.
# Conditionals, causes and contrasts otherwise reset the topic.
_HELP_CONTEXT = re.compile(
    r"((?:[こそあど]れ|趣味|目的|日課|特技|仕事)(?:[はがも]|こそ))"
    r"|((?:[遠近古早]く|とおく|ちかく)から|例えば|たとえば|ならでは)"
    r"|けれ?ど|ともかく|さておき|まずは|それより|なら(?![ぬなずん])ば?|[えけげせぜてでねべめれ]ば"
    r"|(?:[っいしきえけせてねべめれ一-龯]た|[いん]だ)ら"
    r"|(?:[いうくぐすつぬぶむるただな]|ません)(?:ので|から(?![でもには]|こそ))"
)
_HELP_ACTIVITY = re.compile(r"(?:できる|出来る|始められる|続けられる|行える)\Z")
# A demonstrative or location can pick out the person rather than the activity.
_POINTED_PERSON = re.compile(r"(?:[こそあど]の|[こそど]この|あそこの|(?:目の前|向こう|むこう|近く|ちかく|そば|[隣前後横隅奥上中下]|うしろ|後ろ|となり|左|右|隣席|反対側|あっち|こっち|そっち|[左右]側|寝たきり|ねたきり|病[気气]|びょうき|大?(?:怪我|けが|ケガ)|負傷|重[傷症体]|意識不明|体調不良|病床|高[齢龄]|お年寄り|一人暮らし|独り暮らし|車(?:椅子|いす)|くるまいす|迷子|逃げ遅れ|要[介救]護|遭難|被災|水没|避難中|一人|ひとり|独り|入院中|療養中|妊娠中)の)\Z")
_HELP_NOUN_MODIFIER = re.compile(
    r"(?:(?:[私僕俺君彼]|彼女|あなた|自分)(?:たち|ら)?の|(?:ただ|本当|一種|ため|ならでは|趣味|日課|恒例|善意|いつも|ボランティア)の|ちょっとした"
    r"|(?:でも|ずに|だけで)(?:でき|出来)る)\Z"
)


def _help_is_reported(text: str, start: int) -> bool:
    """Keep the topic across a long modifier, stopping at the previous clause."""
    begin = start
    while begin:
        ch = text[begin - 1]
        if ch in "。！？!?；;：:「」『』“”\r\n" or text.endswith("人助けだそう", 0, begin):
            break
        # Keep これは、… and かけずに、… together. Ignore number separators.
        if ch in "、,，.．":
            prev = text[begin - 2] if begin >= 2 else " "
            number = prev.isdecimal() and text[begin].isdecimal()
            if not number and (ch in ".．" or prev not in "はがもそにずてでし"):
                break
        begin -= 1
    if _HELP_NOUN_MODIFIER.search(text, begin, start):
        return True
    topic = reported = False
    for cue in _HELP_CONTEXT.finditer(text, begin, start):
        if not cue[2]:
            reported = bool(cue[1])
            topic = topic or reported
    # In これはスマホがあれば始められる人助け, the condition belongs
    # to the description of the activity rather than a new request.
    return reported or (topic and bool(_HELP_ACTIVITY.search(text, begin, start)))


# A nominal suffix (説明通り) is voiced. A verb before 通り takes
# とおり. Keep the next word intact in 言われた通り + 道具, including
# compounds handled by character fallback rather than the word table.
_DORI_PREFIX = re.compile(r"(?:いつも|[予预][定想告報报]|[計计]画|[約约]束|[時时][間间]|指示|[説说]明|希望|命令|依[頼赖]|案[内內]|想像|[报報]告|[発发]表|注文|見本|[记記][載载])\Z")
# An adjacent loan does not by itself turn a path or a shower into
# a suffix. A plan or instruction can license the suffix before 道 alone.
_DORI_LOAN = re.compile(r"(?:スケジュール|マニュアル|タイムテーブル|プラン|ガイド|シナリオ|ルール|レシピ)\Z")
_TORI_HEADS = ("通り", "通り道", "通りみち", "通り名", "通り雨")
_TORI_VERB_STEMS = {"抜け": "ぬけ", "過ぎ": "すぎ", "越": "こ"}


def _has_dori_prefix(text: str, start: int) -> bool:
    return bool(_DORI_PREFIX.search(text, max(0, start - 3), start)
                or _DORI_LOAN.search(text, max(0, start - 8), start))


# Do not classify がな in 道路がない as a verb ending without a stem.
_TORI_ACTION = re.compile(r"(?:[知通渡戻乗取走作困変売帰守][らりるれろっ]|(?:歩|書|続|置|動|描|開|届|働|向)(?:[きくけこ]|か[なずれせ]|い[たて])|(?:使|買|思|違|迷|追|言)[わいうえおっ]|(?:探|渡|出|話|直|消|貸|押|無く|なく)[さしすせそ]|(?:塞|防|急|繋|泳)[がぎぐげごい]|[呼遊飛運選][ばびぶべぼん]|(?:進|頼|読|飲|休|住)[まみむめもん]|[待持立][たちつてとっ]|(?:教え|覚え|忘れ|決め|捨て|変え|調べ|見つけ|通じ|止め|開け|片付け|集め|見せ|避け|閉じ|借り|過ぎ)(?:[たてるれず]|な[いくかけ]|ま[すしせ]|よう|られ|ち[ゃま]))")


# A counter or a native noun may precede a complete word, e.g. 3名所持
# and 通り雨天気予報. Check that boundary before joining the first two kanji.
_WEATHER_AFTER_RAIN = re.compile(r"雨天[気气氣]")
_COUNT_BEFORE_NAME = re.compile(r"[0-9０-９〇零一二三四五六七八九十百千万萬億亿何数][ \t　]?\Z")


def is_person_ordinal(text: str, start: int) -> bool:
    """Match the ordinal suffix after a headcount, allowing the rendered space."""
    return bool(start > 0 and text.startswith("名目", start)
                and _COUNT_BEFORE_NAME.search(text, max(0, start - 2), start)
                and (not _KANJI_RE.match(text, start + 2) or text.startswith(("以", "迄"), start + 2)))


def _tori_precedes_noun(text: str, start: int, lex: Lexicon) -> bool:
    if _WEATHER_AFTER_RAIN.match(text, start):
        return False
    if text[start:start + 1] not in ("道", "名", "雨") or not _KANJI_RE.match(text, start + 1):
        return False
    if any(text[start:end] in lex.all_surfaces or text[start:end] in lex.simplified_kango
           for end in range(start + 2, min(len(text), start + lex.max_surface_len) + 1)):
        return True
    # In 通り道知ってる, 知 belongs to the following verb.
    return not (NATIVE_ACTION_RE.match(text, start + 1) or _TORI_ACTION.match(text, start + 1))


# In 人通りが多い the noun is voiced. In その人通り過ぎた the verb is not.
_PASSAGE = re.compile(r"(?:ゃ|(?:さえ|すら|は|も|こそ)(?:す(?:る|れ|りゃ)|し(?:[たて]|な[いくかけ]|ま[すせし]|よう|ろ)|せ[ずぬん])|[過す]ぎ|[抜ぬ]け|[越こ][さしすせそ]|[掛かが]か[らりるれろっ]|すがり|[掛か]け)")


def _passage_follows(text: str, end: int) -> bool:
    return bool(_PASSAGE.match(text, end) or _GODAN_CONTINUATION.match(text, end))


_SOCIAL_PREFIX = re.compile(r"(?:友[達达]|友だち|ともだち|友人|家族|親[族戚類]|仲[間间]|[隣邻]|近所|近[隣邻]|会社|職場|同僚|仕事|世[間间]|兄弟|知人|ママ友)\Z")
_SOCIAL_MODIFIER = re.compile(r"(?:ますます|まし(?![たてょ])|ませ(?!ん)|そう(?!$|[。．.!！?？…、,，」』だなのにでかねよもじっ])|がち(?!$|[^ぁ-ゖ]|[だなにので]))")
_ASSOCIATE_CONTINUATION = re.compile(r"(?:き(?:れ(?=$|[^ぁ-ゖ]|[るたてなずぬんそばっ]|ま[すせし])|ら[なずぬせれ]|り(?:ま[すせし]|た[いく]|なさい)|っ[たて]|ろ[うっ]|る(?=$|[^ぁ-ゖ]|[よねかとの]))|つづけ|かね[るたてなま]|まく[らりるれろっ])")

# The crowd nouns have rendaku, while the compound verbs do not.
# Match the inflection too, preserving 人混み + 合流 and 人込み + 入り口.
_CROWD_PREDICATE = re.compile(r"(?:[混込]み[合あ][わいうえおっ]|込み[入い](?:り(?![口ぐ])|[らるれろっ]))")


def _tsukiai_is_verb(text: str, end: int) -> bool:
    # In 人付き合いますます苦手, ますます is a separate adverb.
    if _SOCIAL_MODIFIER.match(text, end) or _ACTIVITY_MODIFIER.match(text, end):
        return False
    return bool(_ASSOCIATE_CONTINUATION.match(text, end) or _GODAN_CONTINUATION.match(text, end))


def _separate_person(word: str, text: str, end: int, lex: Lexicon) -> bool:
    """Check full nouns (助け舟, 通り道) before verb endings and rendaku."""
    if word in ("人通り", "人助け"):
        stem = end - len(word) + 1
        if any(text[stem:stop] in lex.jukujikun_kun
               for stop in range(end + 1, min(len(text), stem + lex.max_surface_len) + 1)):
            return True
    if word in ("人混み", "人込み"):
        return bool(_CROWD_PREDICATE.match(text, end - 2))
    if word == "人通り":
        return _passage_follows(text, end)
    if word == "人助け" and _AMBIGUOUS_HELP_END.match(text, end):
        start = end - len(word)
        if (text.endswith(_RECIPIENT_WORDS, 0, start + 1)
                or _PERSON_REFERENCE.search(text, max(0, start - 4), start)):
            return True
        return bool(_PERSON_OBJECT.search(text, max(0, start - 2), start)
                    and not _help_is_reported(text, start))
    ichidan = word.endswith(("け", "せ", "ね")) and word != "人だすけ"
    if (ichidan or word in _PERSON_VERBAL_NOUN) and _NI_PURPOSE.match(text, end):
        # 趣味の modifies the activity in 趣味の人助けに来た.
        # In 受取人助けに行く the speaker dropped を before the verb.
        start = end - len(word)
        if text.endswith("の", 0, start):
            return bool(_POINTED_PERSON.search(text, max(0, start - 8), start))
        return not _HELP_NOUN_MODIFIER.search(text, max(0, start - 8), start)
    if (ichidan or (word in _PERSON_VERBAL_NOUN and word.endswith("し"))) and text.startswith(("た", "て"), end):
        if word == "人助け":
            start = end - len(word)
            if _POINTED_PERSON.search(text, max(0, start - 8), start):
                return True  # あの人 + 助けて + ほんとに
        return not _ACTIVITY_MODIFIER.match(text, end)
    if ichidan:
        return bool(_ICHIDAN_CONTINUATION.match(text, end))
    if word not in _PERSON_VERBAL_NOUN:
        return False
    # 探して keeps し, while 違って no longer contains the noun's final い.
    if word == "人付き合い":
        return _tsukiai_is_verb(text, end)
    if _GODAN_CONTINUATION.match(text, end):
        return True
    if not word.endswith("し"):
        return False
    if _SEARCH_CONTINUATION.match(text, end):
        return True
    if _HIRA_RE.match(text, end) and _PERSON_NOUN_OKURI.match(text, end - 1):
        return False
    return bool(_SEARCH_PREDICATE.match(text, end))


# Inspect the predicate, not the number or kind of intervening adverbs.
# 会う cannot take 手紙を, but a delivery earlier in the same clause can.
# Consume a full particle like だけが. In ともらった, も starts the verb.
_PERSON_CLAUSE = re.compile(rf"({_FOCUS}{_CASE}?|{_CASE})({_CLAUSE_TEXT})")
_PERSON_EVENT = re.compile(
    r"(?:出|で)?(?:[会逢][いうえおわっ]|あ(?:っ[たて]|おう|い(?=$|[^ぁ-ゖ]|[にまなそ]|た[いくかけ])|え[たてるまなそ]|わ[なずせ]|う(?=$|[^ぁ-ゖ]|[かことねよのまな])))|[話话]しかけ|はなしかけ|近[づ付]|出くわ|ぶつか|すれ違|見つか|助けられ"
    r"|(?:感[謝谢]|挨拶|あいさつ|会[釈释]|電話|电话|相談|商谈|連絡|连络|合流|握手|再会|お辞儀|お礼)(?:[しすさ]|でき)"
    r"|(?:頼|たよ)[らりるれろっ]|(?:褒め|ほめ|叱|怒|笑わ|追いかけ)られ|目が(?:合|あ)[いうえおわっ]"
)
_PERSON_TO_EVENT = re.compile(
    r"(?:[話话]|はな)[さしすせそ]|(?:[別别]|わか)れ|(?:一[緒绪]|いっしょ)に|(?:帰|かえ)[らりるれろっ]|出かけ|歩[きくい]|笑[っいう]"
)
# A noun-like stem needs a verb ending before it can take a direct object.
_STEM_ACTION = (
    r"(?:ま[すしせ]|た(?:[いく]|か[っろ]|けれ|が[らりるれろっ])|な(?:がら|さい|よ)|つつ|そう|っぱなし"
    r"|やす|にく|づら|は(?:し|す)|もし|さえ|に(?:行|来|い[くっき]|き[てた]|くる)|$)"
)
# A polite request or offer can use a continuative stem without て.
# Test the action as well as the ending: お会いしました is a separate clause.
_POLITE_DELIVERY = rf"(?:お(?:{_DELIVERY_STEM}|預かり)|ご?{_DELIVERY_NOUN}){_POLITE_END}"
_DELIVERY_ACTION = re.compile(
    rf"{_POLITE_DELIVERY}|{_DELIVERY_PLAIN}|(?:手渡|渡|返|[託托]|わた)[させそ]|(?:送|配|おく)[られろ]"
    rf"|{_DELIVERY_TE}(?={_STEM_ACTION}|[たてるずぬ]|ち[ゃま]|な[いくかけ]|られ|よう|{_COMPOUND_VERB})"
    r"|持って|(?:頼|たの)(?:[まむめ]|み(?=$|ま[すしせ]|た[いくかけ]|な[がさ]|つつ|に[行来]|直|込)|も[うっ]|ん[だでじど])"
)
# A verb can take the preceding object, a location cannot. Test the
# continuative form as well as the predicate after a location (検査室で確認した).
_OBJECT_NOUN = r"(?:" + _OBJECT_LOAN + r"|保管|受[領领]|受理|[確确][認认]|[開开]封|[返転转]送|[紛纷]失|[検检][査查]|保存|[処处]理)"
_OBJECT_ACTION = re.compile(
    rf"(?:お(?:受け?取り|うけとり|引き取り|[読读よ]み|持ち|取り|開け|預かり)|ご{_OBJECT_NOUN}){_POLITE_END}|"
    + _OBJECT_NOUN + r"(?=$|し(?=$|[たてなまよそちと]|に[行来])|す[るれ]|さ[れせ]|せ[ずぬん]|でき|いた[しす]|なさ)"
    rf"|(?:開き|もらい|拾い|失い|持ち|取り|うけとり|破り|[読读よ]み|書き)(?={_STEM_ACTION})"
    r"|持ち(?:帰|去|出|込|直|運|寄|上げ|かえ|さ[らりるれろっ])|(?:取り|読み|書き)(?:出|直|返|上げ|込)"
    r"|(?:受け?取|引き取|取|うけと|破)[らるれろっ]|(?:もら|拾|失)[うえおわっ]|[読读よ][まむめもん]|持[たつてとっ]"
    r"|開[いかく]|書[かくけこい]|預[かけ]|(?:開け|あけ(?!まして)|捨て|引き受け|分け|見|み)(?=[たてるろずぬ]|ま[すしせ]|な[いくけか]|られ|よう|ち[ゃま])"
)


# A finite action followed by a noun phrase can modify it. In
# 人が送った新しい資料を the adjective and the spelling of 資料 are free.
# The link in 受け取り人が送った後で instead closes the first action.
# The auxiliary chain belongs to the modifier, e.g. 人が送ってくれていた写真.
# 読んで uses the voiced counterpart of 見て and 送って.
_ACTION_STEM = rf"(?:{_DELIVERY_TE}|(?:持|受け?取|引き取|取|破|もら|拾|失)っ|[書開]い|開け|見|み|捨て|引き受け|{_OBJECT_NOUN}し)"
# In a two-object sentence the first object needs its own linked
# action. A modifier of the second object cannot take the first one,
# regardless of its voice or modality (e.g. 読もうとしていた本を).
_OBJECT_LINK = re.compile(
    rf"(?:{_ACTION_STEM}て|[読读よ]んで)(?:{_DELIVERY_AUX}て)*(?!{_DELIVERY_AUX})"
    rf"|[たるむくうすつだい]{_DELIVERY_LINK}"
    rf"|(?:{_OBJECT_NOUN}し|{_DELIVERY_STEM}|[読读よ]み|書き|開け|受け?取り|持ち)(?:ながら|つつ|(?=[一-龯々]{{2,}}))"
)
_OBJECT_PREDICATE = (
    rf"(?:{_DELIVERY_PLAIN}|持つ|[読读よ]む|[書開]く|(?:受け?取|引き取|取|破)る|(?:もら|拾|失)う|(?:開け|見|み|捨て|引き受け)る"
    rf"|(?:{_OBJECT_NOUN}|{_DELIVERY_NOUN})(?:する|しな(?:い|かった)|でき(?:[るた]|な(?:い|かった)))|(?:[わかがさたなばまら](?:れ|せ)?|[えけげせぜてでねべめれ]|見|み)な(?:い|かった)"
    rf"|[おこごそとのぼもろよ]うと(?:する|した|して{_ACTION_AUX})"
    r"|(?:つもり|[予预]定|はず|ところ|ばかり|ばっかり)(?:の|だった|である)|(?:そう|よう|みたい)(?:な|だった)|らし(?:い|かった)|た(?:い|かった)"
    rf"|[えけげせぜてねべめれ](?:る|た|て{_ACTION_AUX})"
    rf"|{_ACTION_STEM}(?:た|て{_ACTION_AUX})|[読读よ]ん(?:だ|で{_ACTION_AUX}))"
    r"(?:(?:こと|事)[がのも](?:な(?:い|かった)|あ(?:る|った)|でき(?:る|た|な(?:い|かった))))?"
)
# In 読むために / 読むので the verb has already taken the preceding
# object. In 読む部屋で it instead modifies the location.
_PRIOR_CLAUSE = re.compile(
    _OBJECT_PREDICATE + rf"(?:{_DELIVERY_LINK}|ため|ように|つもりで|べく|かどうか|前に|まえに)"
    # 読もうと and open-class predicates like 処分するために.
    r"|(?:[おこごそとのぼもろよ]うと(?=$|[、，,])|[一-龯々ァ-ヺー][ぁ-ゖ]{0,8}?(?:[るむくぐすぬぶつうた]|ない|なかった|します|しました|しない)(?:ため(?:に|にも|$)|ので|のに|べく|つもりで|ように|なら|から|まえに|ときに|前に))"
)
_ATTRIBUTIVE_ACTION = re.compile(
    _OBJECT_PREDICATE
    + rf"(?!{_DELIVERY_LINK}|(?:の[はにをがもだでか]|ん[だでじかのよな]|(?:こと|事|はず|わけ|つもり|ところ|ばかり|ばっかり|予定|時点|とき|あと|そう|よう|みたい)(?=$|[だでながをにものはかとら]|じゃ)|らし[いくかけさ]|かどうか))(?=.)"
)
_MODIFIED_CASE = re.compile(r".(?:.*[にはがへでとも]|.*(?:から|より))")


# In 読んで泣いた本, both actions modify 本. Only an explicit link
# (読んでから or 泣いた後で) establishes separate events.
_LINKED_MODIFIER = re.compile(
    # 違う本 can introduce a new object just like 別の本.
    r"(?:(?!違う)[一-龯々](?:[ぁ-ゖ]{0,6}?[たる]|[いん]だ|[うくぐすつぬぶむ])|(?:した|なった|しまった|[っいし]た|[んい]だ|できる|な(?:い|かった)|いう|いわれ[たる]|され[たる]|いわれてい[たる]))"
    rf"(?!{_DELIVERY_LINK}|[んの][だがはをもで])(?=[一-龯々ァ-ヺぁ-ゖA-Za-z *])"
)


def _links_object(rest: str, *, delivery_only: bool = False) -> bool:
    link = _DELIVERY_BREAK.search(rest)
    if not link and not delivery_only:
        link = _OBJECT_LINK.search(rest)
    if not link:
        return False
    if (link[0].endswith(("て", "で", "と", "ながら", "つつ", "けど", "けれど", "が", "のに"))
            and not link[0].endswith(("ので", "まで", "上で", "うえで", "あと", "こと"))
            and not rest.startswith(("から", "以来"), link.end())):
        return not _LINKED_MODIFIER.search(rest, link.end())
    return True


def _separate_person_event(text: str, tail: int) -> bool:
    clause = _PERSON_CLAUSE.match(text, tail)
    if not clause:
        return False
    particle, rest = clause.groups()
    if particle == "の" and rest.endswith(("に", "へ", "まで")):
        return False  # Elliptical destination: 受け取り人の家へ。
    if text.startswith("を", clause.end()) and not _links_object(rest):
        return True
    if particle.endswith(("が", "の", "や", "なら", "ならば", "たら", "れば")) or particle.startswith("として"):
        # Disregard only the modifier. In 人の持つ倉庫へ送った
        # the final 送った can still take the preceding object.
        boundary = 0
        for action in _ATTRIBUTIVE_ACTION.finditer(rest):
            boundary = action.end()
        if boundary and _MODIFIED_CASE.match(rest, boundary):
            rest = rest[boundary:]
    # 返す in ごった返す is intransitive, not an act of returning mail.
    if particle.endswith("で") and re.search(r"ごった(?:返|かえ)[さしすせそ]", rest):
        return True
    if "に" in particle:
        event = _PERSON_EVENT.search(rest)
        if event:
            return not _DELIVERY_ACTION.search(rest, 0, event.start())
        # For other predicates use the same object test as for が or は.
    if particle == "と" and rest.startswith(("なり", "なっ", "なる", "する")):
        return False
    return not (_DELIVERY_ACTION.search(rest) or _OBJECT_ACTION.search(rest))


# A search for the addressee is 受取人 + 探し. After an explicit
# act of receipt, 人探し can instead begin a new activity.
_RECIPIENT_TASK = re.compile(r"(?:(?:探し|さがし)(?!と(?:か|こ[のう]|くらべ|いたわ|けんか))|違い|ちがい)")
_PERSON_PLURAL = re.compile(r"(?:たち|達|ら(?!し))(?=$|[をへにのはもがやかでとならよだ、,，。．.!！?？…「」『』：:；;\s]|及び|又は)")


def _starts_person_word(text: str, pos: int, lex: Lexicon) -> bool:
    """Distinguish 受け取り + 人混み from 受け取り人 + 用."""
    tail = pos + 1
    marker = text.rfind("を", 0, pos)
    received = _RECEIVED_OBJECT.match(text, marker, pos) if marker >= 0 else None
    if received:
        # 手紙を読む modifies 受け取り人 directly. In 読む部屋で the
        # modifier ends earlier, so it need not take the original object.
        start = received.start(1)
        if _PRIOR_CLAUSE.search(text, marker + 1, start):
            received = None
        for action in _ATTRIBUTIVE_ACTION.finditer(text, marker + 1, start + 1):
            modifiers = text[action.end():start]
            if not modifiers or modifiers.endswith(("い", "な", "の", "なる", "ある")):
                received = None
                break
    # A recipient is the person helped unless receiving was itself the
    # preceding predicate (荷物を受け取り + 人助け).
    if (not received or text[pos - 1] != "り") and text.startswith(("助けて", "助けた"), tail):
        return False
    if not received and _RECIPIENT_TASK.match(text, tail):
        return False
    plural = _PERSON_PLURAL.match(text, tail)
    if plural:
        tail = plural.end()
    if received and text[pos - 1] == "り":
        obj = _NEXT_OBJECT.match(text, tail)
        if obj:
            phrase = obj[1] or ""
            destination = _DELIVERY_DESTINATION.search(phrase)
            if not destination or not _links_object(phrase[destination.start():], delivery_only=True):
                return True
        elif _separate_person_event(text, tail):
            return True
    if plural:
        return False
    per = _PER_RECIPIENT.match(text, tail)
    if per:
        context = _OTHER_PEOPLES_AFFAIRS if per[0] == "ごと" else _PERSONAL_MANNER
        return bool(context.match(text, per.end()))
    limit = min(len(text), tail + lex.max_surface_len)
    for end in range(limit, tail + 1, -1):
        following = text[tail:end]
        # When both 助け and 人助け match, check the inflection below.
        if text[pos:end] in lex.jukujikun_kun:
            continue
        if following in lex.all_surfaces or following in lex.simplified_kango:
            return False  # 受取人 + 確認 / 确认, even before しといて
    for end in range(min(len(text), pos + lex.max_surface_len), tail, -1):
        word = text[pos:end]
        if word in lex.all_surfaces:
            # Verify the copula in 人なみだ before splitting なみだぐむ.
            if word == "人なみ" and not _NAMI_END.match(text, end):
                return False
            # 人探し can be a noun, but 探して and 違います are predicates.
            return not _separate_person(word, text, end, lex)
        if _person_adjective_reading(word, text, end, lex):
            return True
    if _HIRA_RE.match(text, tail):
        # Only split a known compound or an attested noun construction.
        # A remote い in きめてもいい？ gives no evidence about 人.
        return bool(_PERSON_KANA_WORD.match(text, tail))
    # An unlisted native noun can have a kanji stem before its kana (人使い).
    # Keep labels like 受取人払い and actions like 受取人書いて separate.
    stem = _PERSON_STEM.match(text, tail)
    if not stem or text.startswith(_RECIPIENT_LABELS, tail) or text[tail] in _ON_SUFFIXES:
        return False
    if text.startswith(("取り", "受け", "引き", "申し"), tail) or REVIEW_PREDICATE_RE.match(text, tail):
        return False
    return bool(_PERSON_NOUN_OKURI.match(text, stem.end()))


# A lexical match must not strand a single on'yomi character that the
# compound fallback used to read. Pair productive head nouns with their
# suffixes. Curated words and predicate boundaries take priority.
_DELIVERY_TERMS = {"配達", "配达", "配送", "発送", "发送", "転送", "转送", "郵送", "邮送", "送付"}
_DELIVERY_KUN = {"先": "さき", "元": "もと", "日": "び"}
_ON_TAILS = "中後時料費員数量率者品用件室部課別期地状所証法業車人網国局代分可順表図間外内上印年型種機次案制権書額力金差版"
_TAIL_ALIASES = str.maketrans("后时费员课别证业车网顺图间机种权书额长发", "後時費員課別証業車網順図間機種権書額長発")
_CLOTHING_NOUNS = {"制服", "洋服", "衣服", "服装"}
_PROFESSION_HEADS = {"研究", "専門", "音楽", "写真", "歴史", "文章", "政治", "翻訳", "発明", "運動", "教育"}
_FORM_HEADS = {"受領", "領収", "伝票", "部門", "順番", "順序", "印鑑"}
_FORM_TAILS = "中後時員数者用件別期状所証法分可順表図間外内上印年型種次案制権書額力量率版"


def extended_kango(text: str, start: int, word: str, lex: Lexicon, opts: ConvertOptions) -> Token | None:
    end = start + len(word)
    if word.endswith("家"):
        # 専門家 can precede 会議. 家 in 研究家族 starts 家族.
        if end < len(text) and text[end] in "族庭具電电計计業业事賃赁屋内系畜財财長长臣主政訓训柄人出探づ作元督":
            return None
    elif _KANJI_RE.match(text, end):
        # 中 starts 中止 in 配送中止. Keep the title before an independent
        # expression such as 部門長 + 引く手あまた or 研究所長 + 引き続き.
        if not (word.endswith(("長", "长"))
                and (text[end] == "引" or any(text[end] == t[0] for t in _long_noun_tails(lex)))
                and not compound_continuation(word, lex).match(text, end)):
            return None
    stem = word[:-1]
    entry = lex.kango_onyomi.get(stem) or lex.simplified_kango.get(stem)
    if not entry or "pinyin" not in entry:
        return None
    head = entry["surface"]
    suffix = word[-1].translate(_TAIL_ALIASES)
    if suffix == "家" and head in _PROFESSION_HEADS:
        allowed = "家"
    elif head in _DELIVERY_TERMS or (head == "完了" and text[max(0, start - 2):start] in _DELIVERY_TERMS):
        allowed = _ON_TAILS
    elif entry.get("pos") == "suru":
        # The adjacent action takes the suffix even in 発送 + 準備中.
        allowed = "中後時"
    elif head.endswith("店") and head[:-1] in _CLOTHING_NOUNS:
        allowed = "内外員長主数"
    elif head == "研究所":
        allowed = "内外員長間別数用"
    elif head == "翌日":
        allowed = "中発分版"
    elif head == "審査":
        allowed = "力量率品件所地業図間案金点差能種次版型"
    elif head in _FORM_HEADS or (len(head) >= 3 and head.endswith(("書", "表"))):
        allowed = _FORM_TAILS + ("長" if head == "部門" else "")
    else:
        return None
    if suffix not in allowed or suffix not in lex.kanji_chars:
        return None
    # A following verb such as 翌日発った or 量る is a separate word.
    if (suffix == "発" and _is_departure(text, end - 1)
            or suffix == "力" and _RIKIMU.match(text, end - 1)
            or _NATIVE_TAIL.match(text, end - 1)):
        return None
    # 分かる, 分ける and friends start an independent word.
    if suffix == "分" and re.match(r"(?:か(?:[りるれろっ]|ら(?:な|せ|ず|ん|れ|ぬ))|け(?!ど|れど)|つ(?!もり)|ち[合あ]|た[れなず])", text[end:end + 4]):
        return None
    char, py = lex.kanji_chars[suffix]
    if suffix == "長":
        py = "zhǎng"  # Head of a department.
    return _make_kango_token(word, {"zh_simp": entry["zh_simp"] + char, "pinyin": entry["pinyin"] + py}, opts)


_COUNT_HONORIFIC = re.compile(r"(?:[様样]|さま)[ \t　]?(?:お|御)?")
_FAMILY_TITLE = {"子": "こ", "父": "とう", "母": "かあ", "兄": "にい",
                 "姉": "ねえ", "孫": "まご", "皆": "みな", "奥": "おく", "神": "かみ"}


def _count_honorific(text: str, start: int) -> bool:
    suffix = _COUNT_HONORIFIC.match(text, start)
    return bool(suffix and (not start or text[start - 1] not in "仕同模異异多一")
                and PER_PERSON_RE.match(text, suffix.end()))


def _match_curated(text: str, start: int, lex: Lexicon, opts: ConvertOptions) -> Token | None:
    """Longest curated match of at least two characters, including mixed scripts."""
    ch = text[start]
    if ch in "様样" and _count_honorific(text, start):
        return Token(surface=ch, stratum=Stratum.JA_KUN, output="様", reading_ja="さま")
    if (ch in _FAMILY_TITLE or ch == "客") and _count_honorific(text, start + 1):
        if ch == "客":
            return _make_kango_token(ch, {"zh_simp": "客", "pinyin": "kè"}, opts)
        return Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja=_FAMILY_TITLE[ch])
    # 説明通り + 抜け道 leaves the unvoiced native stem for this pass.
    if text.endswith("通り", 0, start) and _has_dori_prefix(text, start - 2):
        for stem, reading in _TORI_VERB_STEMS.items():
            if text.startswith(stem, start) and (stem != "越" or re.match(r"[さしすせそ]", text[start + 1:start + 2])):
                return Token(surface=stem, stratum=Stratum.JA_KUN, output=stem, reading_ja=reading)
    if (start >= 2 and text[start - 1] == "名" and text.startswith("目", start)
            and _COUNT_BEFORE_NAME.search(text, max(0, start - 3), start - 1)):
        stem = text[start:start + 2]
        reading = {"目覚": "めざ", "目指": "めざ", "目立": "めだ"}.get(stem)
        if reading:
            return Token(surface=stem, stratum=Stratum.JA_KUN, output=stem, reading_ja=reading)
    if start > 0 and text[start - 1] == "人" and _CROWD_PREDICATE.match(text, start):
        stem = text[start:start + 3]
        return Token(surface=stem, stratum=Stratum.JA_KUN, output=stem,
                     reading_ja="こみい" if stem[-1] in "入い" else "こみあ")
    if text.startswith("名", start) and _COUNT_BEFORE_NAME.search(text, max(0, start - 2), start):
        # 3名目の方 has an ordinal suffix. 30名目標 starts another word.
        if is_person_ordinal(text, start):
            return make_mixed_token("名目", {
                "reading": "めいめ", "pattern": "on+kun",
                "parts": [
                    {"surface": "名", "type": "on", "reading": "めい", "zh_simp": "名", "pinyin": "míng"},
                    {"surface": "目", "type": "kun", "reading": "め", "zh_simp": "目", "pinyin": "mù"},
                ],
            }, opts)
        if (not _KANJI_RE.match(text, start + 1)
                or (text.startswith("所", start + 1) and _NOUN_CONTINUATIONS["所"].match(text, start + 2))
                or text.startswith("目", start + 1)):
            return _make_kango_token("名", {"zh_simp": "名", "pinyin": "míng"}, opts)
    for length in range(min(lex.max_surface_len, len(text) - start), 1, -1):
        word = text[start : start + length]
        if word == "運転手" and text.startswith(("順", "続", "段", "引", "法", "配", "数", "本"), start + length):
            continue
        if word == "社会人" and text.startswith(("数", "気", "材", "員", "口", "権"), start + length):
            continue
        if word == "人口" and (text.startswith(("座", "紅", "笛", "癖", "元", "調", "実"), start + length)
                             or (_POINTED_PERSON.search(text, 0, start)
                                 and text.startswith(("を開", "をあ", "が悪", "を閉", "が上手"), start + length))):
            return Token(surface="人", stratum=Stratum.JA_KUN, output="人", reading_ja="ひと")
        # In 制服部門 or 洋服部分, 部 starts the next word, not a surname.
        if word == "服部" and text.startswith(("門", "分", "品", "署", "材", "屋", "隊"), start + length):
            continue
        if word == "雨天" and _WEATHER_AFTER_RAIN.match(text, start) and "雨" in lex.jukujikun_kun:
            return Token(surface="雨", stratum=Stratum.JA_KUN, output="雨",
                         reading_ja=lex.jukujikun_kun["雨"]["reading"])
        # Check the suffix before accepting the longer 通り抜け. In
        # いつも通り抜ける, いつも can instead modify the verb directly.
        if (word.startswith("通り") and word[2:] in _TORI_VERB_STEMS and _has_dori_prefix(text, start)
                and (not text.endswith("いつも", 0, start) or _KANJI_RE.match(text, start + length))):
            return Token(surface="通り", stratum=Stratum.JA_KUN, output="通り", reading_ja="どおり")
        if word in _TORI_HEADS:
            next_noun = _tori_precedes_noun(text, start + 2, lex)
            nominal_prefix = _has_dori_prefix(text, start)
            if word == "通り" and not nominal_prefix and _passage_follows(text, start + 2):
                return Token(surface=word, stratum=Stratum.JA_KUN, output=word, reading_ja="とおり")
            voiced = nominal_prefix or (start > 0 and KATA_RUN_RE.match(text, start - 1)
                                        and (word == "通り" or next_noun))
            after_clause = word == "通り" and start > 0 and text[start - 1] in "たるうのむくすぶぐ"
            if voiced or after_clause or next_noun:
                nominal = start >= 2 and text[start - 1] != "人" and all(_KANJI_RE.match(ch) for ch in text[start - 2:start])
                return Token(surface="通り", stratum=Stratum.JA_KUN, output="通り",
                             reading_ja="どおり" if voiced or nominal else "とおり")
        if word == "通り":
            continue
        if word == "通り越" and not re.match(r"[さしすせそ]", text[start + length:start + length + 1]):
            continue
        if word in ("長引", "長居") and not compound_continuation("長", lex).match(text, start + 1):
            continue
        if word in lex.jukujikun_kun:
            if (word.startswith("人") and "人" in lex.jukujikun_kun
                    and (word[1:] in lex.jukujikun_kun or word in ("人混み", "人込み"))
                    and _separate_person(word, text, start + length, lex)):
                # この人助けて separates ひと and たすけ. Let the next step
                # match the unvoiced stem, just as it does after を.
                word = "人"
            entry = lex.jukujikun_kun[word]
            # 友達付き合い and 家族付き合い keep their own prefix readings.
            # 友達との付き合い has a separate, unvoiced noun.
            if (word == "付き合い" and _SOCIAL_PREFIX.search(text, max(0, start - 4), start)
                    and not _tsukiai_is_verb(text, start + length)):
                return Token(surface=word, stratum=Stratum.JA_KUN, output=word, reading_ja="づきあい")
            # In 手渡し方法 only 手渡し is native. Leave 方 for 方法.
            if (word.endswith("方") and entry.get("reading", "").endswith("かた")
                    and _METHOD_NOUN.match(text, start + length - 1)):
                stem = word[:-1]
                return Token(surface=stem, stratum=Stratum.JA_KUN, output=stem, reading_ja=entry["reading"][:-2])
            kind = entry.get("kind", "kun_compound")
            return Token(
                surface=word,
                stratum=Stratum.JA_JUKUJIKUN if kind in ("jukujikun", "ateji") else Stratum.JA_KUN,
                output=word,
                reading_ja=entry.get("reading", ""),
                note=entry.get("note", ""),
            )
        if word[0] == "人" and (reading := _person_adjective_reading(word, text, start + length, lex)):
            return Token(surface=word, stratum=Stratum.JA_KUN, output=word, reading_ja=reading)
        # Test for an omitted particle before accepting a longer entry,
        # including mixed nouns such as 受取人数 in 受取人数えて.
        if (length >= 3 and word[-1] in REVIEW_PREDICATE_STEMS
                and REVIEW_PREDICATE_RE.match(text, start + length - 1)
                and (word[:-1] in lex.kango_onyomi or word[:-1] in lex.simplified_kango
                     or word[:-1] in lex.false_friends or word[:-1] in lex.mixed_readings)):
            continue
        if length == 2 and MEAL_VERB_RE.match(text, start):
            continue  # Let the native verb guard keep 朝食べた and 昼食った in Japanese.
        # A month makes 一日 a calendar date, even in 四月一日中に or 四月一日中止.
        if word == "一日中" and start > 0 and text[start - 1] == "月":
            continue
        if (length >= 3 and COMPOUND_BOUNDARY_RE.search(word)
                and compound_continuation(word, lex).match(text, start + length)
                and (word[:-1] in lex.kango_onyomi or word[:-1] in lex.false_friends
                     or word[:-1] in lex.simplified_kango or word[:-1] in lex.mixed_readings)):
            continue
        if word in lex.mixed_readings:
            entry = lex.mixed_readings[word]
            # Longer 人数 matched first. Only split off 人 when it begins a word.
            if word in _RECIPIENT_WORDS and _starts_person_word(text, start + length - 1, lex):
                stem = word[:-1]
                return Token(surface=stem, stratum=Stratum.JA_KUN, output=stem,
                             reading_ja=entry["parts"][0].get("reading", ""))
            return make_mixed_token(word, entry, opts)
        if word in lex.false_friends:
            return _make_false_friend_token(word, lex.false_friends[word], opts)
        if word in lex.kango_onyomi:
            return _make_kango_token(word, lex.kango_onyomi[word], opts)
        if word in lex.simplified_kango:
            entry = lex.simplified_kango[word]
            if "literal_zh" in entry:
                return _make_false_friend_token(word, entry, opts)
            return _make_kango_token(word, entry, opts)
        if length >= 3 and (compound := extended_kango(text, start, word, lex, opts)):
            return compound
    return None


# These suffixes also occur before casual requests like 制服代払って.
# Check the noun on the left and native inflections on the right.
_LOOK_AT = re.compile(r"見(?:[るれろたてずぬん]|ま[すしせ]|な[いくかけきがさよ]|ね[ばえぇ]|られ|よう|よっ|そう|せ|ちゃ|ちま|に[行い来きく])")
# 出る and 出す need different readings. Keep the whole verb in the Japanese
# voice. Accept simplified stems when checking annotations from a pasted line.
NATIVE_ACTION_RE = re.compile(r"(?:[見见出](?:[るれろたてずぬん]|ま[すしせ]|な[いくかけきがさよ]|ね[ばえぇ]|られ|よう|よっ|そう|せ|ちゃ|ちま|に[行い来きく])|来(?:[るれいたて]|な[いくかけきがさよ]|ま[すしせ]|よう|そう|られ)|[読读](?:[みむめ]|ま[なずれせぬん]|も[うっ]|ん[だでじど])|[聞闻行](?:[きくけ]|か[なずれせぬん]|こ[うっ]|[いっ][たて])|[届開开置]か(?:な(?:[いくきけ]|か[っろ]|さそう)|ず|ぬ|ねば))")
# A vessel type takes 船 as せん. 船で after a trip is independent.
_VESSEL_TYPES = ("調査", "调查", "連絡", "连络", "練習", "练习", "訓練", "训练", "研究", "観測", "观测", "探査", "探查", "測量", "测量", "実習", "实习", "輸送", "输送", "巡視", "巡视", "救助", "病院", "旅客", "貨物", "货物", "漁業", "渔业", "高速", "遊覧", "游览", "飛行", "飞行", "観光", "观光")
_CLOTHING_SUFFIXES = "地学美展業品式費料用論史類観内圧質型数熱量感性"
_BOUND_SUFFIXES = {
    "類": (("服", "服装"), re.compile(r"類(?![似型別語比例推])")),
    "史": (("服", "服装"), re.compile(r"史(?![料実上学跡書劇家])")),
    "集": (("書", "书"), re.compile(r"集(?!め|ま[らりるれろっ]|[いうえわ]|おう|った|って(?!何|なに|さ|$|[^ぁ-ゖ])|[合計计中団团積会録客約荷配])")),
    "代": (("服", "服装"), re.compile(r"代(?![わえ]|っ[てた](?!何|なに|さ|$|[^ぁ-ゖ])|[行理金表替用価价償偿官数名署車车休納纳謝谢])")),
}


# Productive nominal suffixes include 値 in 基準値 and 史 in 文化史.
# A particle or a sentence ending alone cannot turn an unrelated word
# (社員旅行 船で) or a negative verb (試験結果 届かなかった) into a suffix.
_NOMINAL_SUFFIXES = "値史学度性論感式説美展誌類質観派層界院会士庁省館欄項例題群系賞税比章編籍校団格計区社点等源号技領"
_COMPOUND_NOUN_END = re.compile(r"(?:$|[^ぁ-ゖ]|[をはのへや]|に(?!く[いくかけ])|が(?![りらるれっ])|も(?![うっ])|と(?![りらるれっ])|[でだ]|から|より|まで|だけ|なら|じゃ|か(?:も|な)(?=$|[^ぁ-ゖ]|[ぁあねよ])|など|しか|さえ|ほど)")


def _in_on_compound(tokens: list[Token], tail: str, *, noun_end: bool = False) -> bool:
    """Keep the final suffix in 制服注文数 and 発送確認書 after matching each noun."""
    if not tokens:
        return False
    on = (Stratum.ZH_ONYOMI, Stratum.ZH_FALSE_FRIEND)
    if tokens[-1].stratum not in on:
        return False
    suffix = tail.translate(_TAIL_ALIASES)
    # Two nouns alone do not license another on-reading (会議資料見ない).
    if suffix == "書":
        return True  # Also attaches directly to an action, e.g. 確認書.
    if tokens[-1].surface in _CLOTHING_NOUNS and (suffix in _CLOTHING_SUFFIXES or suffix in _ON_TAILS):
        return True
    if len(tokens) < 2 or tokens[-2].stratum not in on:
        return False
    if suffix in _ON_TAILS or (noun_end and suffix in _NOMINAL_SUFFIXES):
        return True
    if not noun_end:
        return False
    # An initial match for 審査 may be several words back in the
    # original compound (審査 + 結果 + 通知 + 文). Stop at any other token.
    for index in range(len(tokens) - 2, -1, -1):
        if tokens[index].stratum not in on:
            break
        head = tokens[index].surface
        if (head.startswith(("審査", "审查")) or head in _CLOTHING_NOUNS
                or head in _DELIVERY_TERMS or head in _FORM_HEADS or head == "研究所"):
            return True
    return False


def _takes_on_suffix(previous: Token, lex: Lexicon) -> bool:
    if previous.stratum == Stratum.MIXED_READING:
        return True
    if previous.stratum != Stratum.ZH_ONYOMI:
        return False
    entry = lex.kango_onyomi.get(previous.surface) or lex.simplified_kango.get(previous.surface)
    return bool(entry and entry.get("pos") == "noun")


def _fallback_kanji(run: str, lex: Lexicon, opts: ConvertOptions) -> list[Token]:
    """Within a compound, group the fully known suffix and handle earlier characters singly."""
    # Keep the display span while looking up 长文 after a title boundary.
    chars = "長" + run[1:] if run.startswith("长") and compound_continuation("长", lex).match(run, 1) else run
    suffix = len(run)
    while suffix and chars[suffix - 1] in lex.kanji_chars:
        suffix -= 1

    tokens: list[Token] = []
    for i, ch in enumerate(run):
        if i == len(run) - 1 and ch in lex.kango_onyomi:
            tokens.append(_make_kango_token(ch, lex.kango_onyomi[ch], opts))
        elif chars[i] not in lex.kanji_chars:
            tokens.append(Token(
                surface=ch,
                stratum=Stratum.JA_KUN,
                output=ch,
                unresolved=True,
                confidence="heuristic",
            ))
        else:
            word = run[i:] if i == suffix else ch
            lookup = chars[i:] if i == suffix else chars[i]
            zh_simp = "".join(lex.kanji_chars[c][0] for c in lookup)
            pinyin = "".join(lex.kanji_chars[c][1] for c in lookup)
            tokens.append(Token(
                surface=word,
                stratum=Stratum.ZH_ONYOMI,
                output=zh_simp if opts.script == "simplified" else word,
                pinyin=pinyin,
                zh_simp=zh_simp,
                note=("On'yomi compound inferred via Joyo kanji character table" if len(word) > 1
                      else "Single kanji inside compound inferred via character table"),
                confidence="heuristic",
            ))
            if i == suffix:
                break
    return tokens


def _count_numeral(digits: str) -> str:
    """Render up to three groups of four digits for a Mandarin reading."""
    number = str(int(digits.replace(",", "").replace("，", "")))
    chars = []
    zero = group = False
    for i, digit in enumerate(number):
        power = len(number) - i - 1
        if digit == "0":
            zero = True
        else:
            if zero:
                chars.append("零")
                zero = False
            if i or power % 4 != 1 or digit != "1":
                chars.append("零一二三四五六七八九"[int(digit)])
            chars.append(("", "十", "百", "千")[power % 4])
            group = True
        if group and power % 4 == 0:
            chars.append(("", "万", "億")[power // 4])
            zero = group = False
    return "".join(chars) or "零"


def _per_person(text: str, start: int, lex: Lexicon, opts: ConvertOptions) -> Token | None:
    """In 1人当たり, 人 belongs to the count. 人当たり alone means demeanor."""
    match = PER_PERSON_RE.match(text, start)
    if not match or (start and text[start - 1] in "0123456789０１２３４５６７８９〇零一二三四五六七八九十百千万萬億亿"):
        return None
    count = match[3] or _count_numeral(match[1]) + match[2]
    if count in ("一", "二"):
        entry = lex.jukujikun_kun.get(count + "人")
        if not entry:
            return None
        return Token(surface=match[0], stratum=Stratum.JA_JUKUJIKUN,
                     output=match[0], reading_ja=entry["reading"])
    chars = count.replace("〇", "零").replace("萬", "万").replace("亿", "億") + "人"
    if not all(c in lex.kanji_chars for c in chars):
        return None
    return _make_kango_token(match[0], {
        "zh_simp": match[0].replace("萬", "万").replace("億", "亿"),
        "pinyin": "".join(lex.kanji_chars[c][1] for c in chars),
    }, opts)


def _clock_hour(text: str, start: int, lex: Lexicon, opts: ConvertOptions) -> Token | None:
    """Read 0–24時 and 時半 as clock units, excluding compounds such as 時間."""
    match = _CLOCK_RE.match(text, start)
    if not match or _KANJI_RE.match(text, match.end()):
        return None
    hour = int(match[1])
    if hour > 24:
        return None
    chars = _count_numeral(match[1]) + "時" + (match[2] or "")
    if not all(c in lex.kanji_chars for c in chars):
        return None
    zh_simp = match[0].replace("時", "时")
    return Token(
        surface=match[0], stratum=Stratum.ZH_ONYOMI,
        output=zh_simp if opts.script == "simplified" else match[0],
        zh_simp=zh_simp, pinyin="".join(lex.kanji_chars[c][1] for c in chars),
        confidence="heuristic",
    )


def segment(
    text: str,
    options: ConvertOptions | None = None,
    lexicon: Lexicon | None = None,
) -> list[Token]:
    """Segment Japanese input text into Trilingual-classified tokens."""
    opts = options or ConvertOptions()
    lex = lexicon or get_default_lexicon()
    tokens: list[Token] = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]

        # 1. Punctuation / whitespace
        m_punct = _SPACE_PUNCT_RE.match(text, i)
        if m_punct:
            span = m_punct.group(0)
            tokens.append(Token(surface=span, stratum=Stratum.PUNCT, output=span, confidence="passthrough"))
            i = m_punct.end()
            continue

        # 2. Read a numeral together with its counter before Latin passthrough.
        quantity = _clock_hour(text, i, lex, opts) or _per_person(text, i, lex, opts)
        if quantity:
            tokens.append(quantity)
            i += len(quantity.surface)
            continue

        # Existing Latin words / numbers
        m_latin = _LATIN_NUM_RE.match(text, i)
        if m_latin:
            span = m_latin.group(0)
            tokens.append(
                Token(
                    surface=span,
                    stratum=Stratum.FOREIGN_LATIN,
                    output=span,
                    en=span,
                    confidence="passthrough",
                )
            )
            i = m_latin.end()
            continue

        # 3. Foreign ateji kanji (e.g., 珈琲 -> coffee)
        ateji_hit = None
        for ateji_surface in _FOREIGN_ATEJI:
            if text.startswith(ateji_surface, i):
                ateji_hit = ateji_surface
                break
        if ateji_hit:
            en, note = _FOREIGN_ATEJI[ateji_hit]
            tokens.append(
                Token(
                    surface=ateji_hit,
                    stratum=Stratum.EN_KATAKANA,
                    output=en,
                    en=en,
                    note=note,
                )
            )
            i += len(ateji_hit)
            continue

        # 4. Contiguous katakana run
        m_kata = KATA_RUN_RE.match(text, i)
        if m_kata:
            parts = segment_katakana(m_kata, lex, opts)
            tokens.extend(parts)
            i += sum(len(part.surface) for part in parts)
            continue

        if ch in "時时" and CARVE_RE.match(text, i):
            tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja="とき"))
            tokens.append(Token(surface="刻", stratum=Stratum.JA_KUN, output="刻", reading_ja="きざ"))
            i += 2
            continue

        # 5. Multi-script curated match (e.g., お土産, やり方, 新しい)
        matched = _match_curated(text, i, lex, opts)
        if matched:
            tokens.append(matched)
            i += len(matched.surface)
            continue

        # 6. Kanji handling (single kanji & unseen multi-kanji runs)
        if _is_kanji(ch):
            # 達 marks the same plural as たち, also after a recipient suffix.
            if ch == "達" and text.endswith("人", 0, i) and _PERSON_PLURAL.match(text, i):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja="たち"))
                i += 1
                continue
            # The conjunction in 人及び車 starts at the second kanji.
            if ch == "人" and ch in lex.jukujikun_kun and (text.startswith(("及び", "又は"), i + 1)
                    or _PERSON_PLURAL.match(text, i + 1)):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja=lex.jukujikun_kun[ch]["reading"]))
                i += 1
                continue
            # 今 before a delivery or contact is the adverb いま. Do not
            # leave 今[jīn] when a curated verb starts at the next kanji.
            if (ch == "今" and ch in lex.jukujikun_kun and _KANJI_RE.match(text, i + 1)
                    and (text[i + 1:i + 3] in _DELIVERY_TERMS or _DELIVERY_ACTION.match(text, i + 1)
                         or _PERSON_EVENT.match(text, i + 1) or _PERSON_TO_EVENT.match(text, i + 1))):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja=lex.jukujikun_kun[ch]["reading"]))
                i += 1
                continue
            # Keep 服って and 服代 distinct from the surname 服部 matched above.
            if (ch == "服" and ch in lex.kango_onyomi
                    and (text.startswith("代", i + 1) or _LOOK_AT.match(text, i + 1) or not _KANJI_RE.match(text, i + 1))):
                tokens.append(_make_kango_token(ch, lex.kango_onyomi[ch], opts))
                i += 1
                continue
            # ない and に can look like noun particles after omitted を.
            if (ch == "見" and tokens and (tokens[-1].surface in _CLOTHING_NOUNS or tokens[-1].surface == "服")
                    and _LOOK_AT.match(text, i)):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja="み"))
                i += 1
                continue
            # って may be a quote (衣服圧って) or part of 買って.
            if (ch in _CLOTHING_SUFFIXES and tokens and tokens[-1].surface in _CLOTHING_NOUNS
                    and ch in lex.kanji_chars and text.startswith("って", i + 1)):
                tokens.extend(_fallback_kanji(ch, lex, opts))
                i += 1
                continue
            if ch in _BOUND_SUFFIXES and tokens and ch in lex.kanji_chars:
                endings, pattern = _BOUND_SUFFIXES[ch]
                if (tokens[-1].surface.endswith(endings) and _takes_on_suffix(tokens[-1], lex)
                        and pattern.match(text, i)):
                    tokens.extend(_fallback_kanji(ch, lex, opts))
                    i += 1
                    continue
            # A retained method stem can precede 方向 + verb without を.
            # The degree marker in 読み方位は follows the whole word 読み方.
            if ch == "方" and tokens and _METHOD_NOUN.match(text, i) and tokens[-1].surface + ch in lex.jukujikun_kun:
                tokens.extend(_fallback_kanji(text[i:i + 2], lex, opts))
                i += 2
                continue
            if (ch == "位" and tokens and tokens[-1].surface.endswith("方")
                    and tokens[-1].reading_ja.endswith("かた") and not _KANJI_RE.match(text, i + 1)):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja="くらい"))
                i += 1
                continue
            # A native stem can precede a second kanji, as in 長過ぎる.
            # Once the title has been ruled out, 長い can modify kana nouns too.
            standalone_long = ch == "長" and text.startswith(("長い", "長く", "長そう"), i)
            departure = ch == "発" and text.endswith("翌日", 0, i) and _is_departure(text, i)
            if ch == "力" and _RIKIMU.match(text, i):
                tokens.append(_make_kango_token(ch, {"zh_simp": ch, "reading": "りき", "pinyin": "lì"}, opts))
                i += 1
                continue
            if ch == "力" and (not i or not _is_kanji(text[i - 1])) and not _KANJI_RE.match(text, i + 1):
                tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja="ちから"))
                i += 1
                continue
            native_tail = ch in ("量", "率") and (
                _NATIVE_TAIL.match(text, i) or (text.endswith("を", 0, i) and text.startswith("量って", i))
            )
            if (ch in ("量", "率") and not native_tail and not _KANJI_RE.match(text, i + 1)
                    and ch in lex.kanji_chars and (_starts_with_grammar_follower(text, i + 1)
                                                  or text.startswith(("って", "いま"), i + 1))):
                tokens.extend(_fallback_kanji(ch, lex, opts))
                i += 1
                continue
            if native_tail or departure or standalone_long or (ch in REVIEW_PREDICATE_STEMS and REVIEW_PREDICATE_RE.match(text, i)):
                previous = tokens[-1].surface if tokens else ""
                alias = previous + ("书" if ch == "書" else ch)
                if (native_tail or departure or ch in ("数", "長")
                        or ch == "書" and _in_on_compound(tokens, ch) or previous + ch in lex.kango_onyomi
                        or previous + ch in lex.false_friends or alias in lex.simplified_kango):
                    # 長ければ usually belongs to 長い, unlike 長けて.
                    reading = {"表わ": "あら", "後れ": "おく"}.get(text[i:i + 2], REVIEW_PREDICATE_STEMS[ch])
                    if text.startswith("長け", i) and not text.startswith("長ければ", i):
                        reading = "た"
                    tokens.append(Token(surface=ch, stratum=Stratum.JA_KUN, output=ch, reading_ja=reading))
                    i += 1
                    continue
            j = i
            while j < n and _is_kanji(text[j]):
                if j > i and (PER_PERSON_RE.match(text, j)
                              or (text[j] in "様样" and _count_honorific(text, j))):
                    break
                # Keep the number with its counter, even before a native
                # predicate with okurigana such as 三名 + 目覚めた.
                if (j > i and text[j] == "目" and text[j - 1] == "名"
                        and _COUNT_BEFORE_NAME.search(text, max(0, j - 3), j - 1)
                        and not is_person_ordinal(text, j - 1)):
                    break
                if (j > i and text.startswith("通り", j)
                        and (_has_dori_prefix(text, j) or (_PASSAGE.match(text, j + 2)
                              and all(c in lex.kanji_chars for c in text[i:j])))):
                    break
                # Keep the full clause available for 受け取り人 and 翌日発って,
                # even after a kanji adverb like 結局.
                if j > i and text[j] in "受翌時" and text.startswith(("受け取り", "受取り", "受取人", "翌日発", "時刻"), j):
                    break
                # A prefix like 修学 may not be in the dictionary. Return to
                # word lookup after 旅行 before a standalone means of travel.
                if (j >= i + 2 and text.endswith("旅行", i, j)
                        and text[j] in "船車" and not _KANJI_RE.match(text, j + 1)):
                    break
                # Require a known noun on the left (海外旅行 + 行かない).
                # Otherwise keep the intact run, e.g. 記者会見に行く or 直行かな.
                if j >= i + 2 and NATIVE_ACTION_RE.match(text, j):
                    heads = (text[k:j] for k in range(max(i, j - lex.max_surface_len), j - 1))
                    if any(s in lex.kango_onyomi or s in lex.simplified_kango or s in lex.false_friends for s in heads):
                        break
                j += 1
            run = text[i:j]

            if run == "外出" and text.startswith(("せず", "せぬ", "せん", "せよ", "しま", "しな", "しよ"), j):
                tokens.extend(_fallback_kanji(run, lex, opts))
                i = j
                continue
            if run in _KUN_S_STEMS and has_s_verb_ending(text, j):
                tokens.append(Token(surface=run, stratum=Stratum.JA_KUN, output=run, reading_ja=_KUN_S_STEMS[run]))
                i = j
                continue

            # 書く takes 書いて, so って quotes the noun in 発送確認書って.
            quoted_document = (run.endswith(("書", "书")) and text.startswith("って", j)
                               and _in_on_compound(tokens, run[-1]))

            # 6a. Single kanji
            if len(run) == 1:
                # 1-kanji on'yomi -じる / -ずる / -する verbs (e.g. 信じる, 感じる, 訳す, 関する)
                if run in _ONE_KANJI_ONYOMI_VERB_STEMS and (
                    has_s_verb_ending(text, j) if run == "訳" else text.startswith(_ONYOMI_VERB_ENDINGS, j)
                ):
                    zh_simp, py = _ONE_KANJI_ONYOMI_VERB_STEMS[run]
                    out = zh_simp if opts.script == "simplified" else run
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.ZH_ONYOMI,
                            output=out,
                            pinyin=py,
                            zh_simp=zh_simp,
                            note="Single-kanji on'yomi verb stem",
                        )
                    )
                    i = j
                    continue

                if (run == "船" and run in lex.kanji_chars and tokens
                        and tokens[-1].surface in _VESSEL_TYPES):
                    tokens.extend(_fallback_kanji(run, lex, opts))
                    i = j
                    continue
                if run in _DELIVERY_KUN and tokens and tokens[-1].surface in _DELIVERY_TERMS:
                    tokens.append(Token(surface=run, stratum=Stratum.JA_KUN, output=run, reading_ja=_DELIVERY_KUN[run]))
                    i = j
                    continue

                # 中 after the activity 人探し is ちゅう. 中止 already matched
                # as a whole word, while 部屋の中 below keeps the native reading.
                if run == "中" and text.endswith(("探し", "さがし"), 0, i) and run in lex.kanji_chars:
                    tokens.extend(_fallback_kanji(run, lex, opts))
                    i = j
                    continue

                # Single kanji followed by okurigana (NOT a particle/copula) -> kun'yomi verb/adj stem
                if (not quoted_document and not _starts_with_grammar_follower(text, j)
                        and not (run == "人" and _PERSON_CLAUSE.match(text, j))):
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.JA_KUN,
                            output=run,
                            note="Kanji stem with Japanese okurigana (kun'yomi)",
                            confidence="heuristic",
                        )
                    )
                    i = j
                    continue

                # Single kanji in curated kango_onyomi (e.g. 本, 駅, 線, 点, 的, 化) when followed by grammar/punct
                if run in lex.kango_onyomi:
                    tokens.append(_make_kango_token(run, lex.kango_onyomi[run], opts))
                    i = j
                    continue

                # Single kanji in jukujikun_kun (e.g. 私, 人, 心, 水, 時間-less 時)
                if run in lex.jukujikun_kun:
                    entry = lex.jukujikun_kun[run]
                    reading = entry.get("reading", "")
                    if run == "何" and reading == "なに" and text.startswith(("です", "だ"), j):
                        reading = "なん"
                    tokens.append(
                        Token(
                            surface=run,
                            stratum=Stratum.JA_KUN,
                            output=run,
                            reading_ja=reading,
                            note=entry.get("note", ""),
                        )
                    )
                    i = j
                    continue

                # 会議費 leaves 費 after 会議. Respect stronger lexical matches and
                # okurigana, including the や of 費やす when を is omitted.
                # Restore a stranded compound suffix only after checking for
                # native words and inflections (制服見ます, 配送報告書く).
                compound_tail = (_in_on_compound(tokens, run, noun_end=bool(_COMPOUND_NOUN_END.match(text, j)))
                                 and not NATIVE_ACTION_RE.match(text, i)
                                 and not text.startswith(("ます", "たい"), j)
                                 and not REVIEW_PREDICATE_RE.match(text, i))
                if (run in lex.kanji_chars and tokens
                        and (compound_tail or run in _ON_SUFFIXES and _takes_on_suffix(tokens[-1], lex))
                        and not (run == "分" and text.startswith(("か", "け", "つ", "ち", "た"), j))
                        and not (run == "費" and REVIEW_PREDICATE_RE.match(text, i))):
                    tokens.extend(_fallback_kanji(run, lex, opts))
                    i = j
                    continue

                # Default single kanji -> keep Japanese (conservative: avoid turning rare kun kanji into Chinese)
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KUN,
                        output=run,
                        confidence="heuristic",
                    )
                )
                i = j
                continue

            # 6b. Multi-kanji run not matched whole by step 5
            # Guard: compound kun'yomi verb stem followed by okurigana (e.g. 見直す, 思い出す, 書き込む)
            if (run == "見直" and text.startswith("そう", j)) or (
                    not quoted_document and not _starts_with_grammar_follower(text, j)):
                tokens.append(
                    Token(
                        surface=run,
                        stratum=Stratum.JA_KUN,
                        output=run,
                        note="Compound kanji stem with okurigana (kun'yomi verb/adjective)",
                        confidence="heuristic",
                    )
                )
                i = j
                continue

            # Scan once, stopping each unmatched stretch at the next curated word.
            start = 0
            probe = 1  # Step 5 already checked the beginning of this run.
            while probe < len(run):
                matched = _match_curated(run, probe, lex, opts)
                if not matched:
                    probe += 1
                    continue
                tokens.extend(_fallback_kanji(run[start:probe], lex, opts))
                tokens.append(matched)
                probe += len(matched.surface)
                start = probe
            tokens.extend(_fallback_kanji(run[start:], lex, opts))
            i = j
            continue

        # 7. Hiragana & remaining Japanese grammar text
        j = i
        while j < n and _is_hira(text[j]):
            # Stop early if a multi-script lexicon entry starts at j (e.g. お土産, やり方)
            if j > i:
                stop_here = False
                for length in range(min(lex.max_surface_len, n - j), 1, -1):
                    cand = text[j : j + length]
                    if cand in lex.jukujikun_kun or cand in lex.mixed_readings:
                        stop_here = True
                        break
                if stop_here:
                    break
            j += 1
        if j > i:
            span = text[i:j]
            tokens.append(
                Token(
                    surface=span,
                    stratum=Stratum.JA_GRAMMAR,
                    output=span,
                    reading_ja=span,
                )
            )
            i = j
            continue

        # 8. Any other symbol/character
        tokens.append(Token(surface=ch, stratum=Stratum.PUNCT, output=ch, confidence="passthrough"))
        i += 1

    return tokens
