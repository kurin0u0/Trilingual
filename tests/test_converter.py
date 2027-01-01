"""Unit tests for Trilingual multi-format conversion and rendering options."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from trilingual.converter import convert
from trilingual.linter import lint
from trilingual.lexicon import Lexicon
from trilingual.models import ConvertOptions
from trilingual.tts import to_ssml, to_tts_segments


READING_CASES = json.loads(Path(__file__).with_name("reading_parity.json").read_text(encoding="utf-8"))


class ConverterTests(unittest.TestCase):
    def test_all_six_formats(self) -> None:
        src = "今日のミーティングで計画を確認します。"
        for fmt in ("natural", "ruby", "spoken", "breakdown", "html", "json"):
            res = convert(src, options=ConvertOptions(format=fmt))
            self.assertTrue(res.rendered.strip(), f"Empty output for format={fmt}")
        json_res = convert(src, options=ConvertOptions(format="json"))
        parsed = json.loads(json_res.rendered)
        self.assertEqual(parsed["source"], src)
        self.assertIn("tokens", parsed)
        self.assertIn("stats", parsed)

    def test_false_friends_literal_vs_semantic(self) -> None:
        src = "日本語を勉強すれば大丈夫かな。"
        lit = convert(src, options=ConvertOptions(false_friends="literal"))
        sem = convert(src, options=ConvertOptions(false_friends="semantic"))
        self.assertIn("勉强", lit.natural)
        self.assertIn("大丈夫", lit.natural)
        self.assertIn("学习", sem.natural)
        self.assertIn("没问题", sem.natural)
        self.assertIn("miǎnqiǎng", lit.spoken)
        self.assertIn("xuéxí", sem.spoken)
        for ending in ("。", "って言っただけ。", "と話したよ。"):
            self.assertIn("下单[xiàdān]書くもんね", convert(
                "次は私が注文書くもんね" + ending, ConvertOptions(false_friends="semantic")).ruby)
        for form in ("注文書", "注文书"):
            self.assertEqual(convert(form).spoken, "zhùwénshū")
            self.assertEqual(convert(form, ConvertOptions(false_friends="semantic")).ruby, "订单[dìngdān]")
        for form, note in (("注文書です。", "注文書"), ("注文書いた。", "注文")):
            self.assertEqual([i.span for i in lint(form).issues if i.code == "FALSE_FRIEND_NOTE"], [note])

    def test_spacing_around_pinyin_english_and_cjk_punctuation(self) -> None:
        src = "今日のミーティング、重大なバグを確認！"
        res = convert(src)
        self.assertEqual(res.natural, "今日の meeting、重大な bug を确认！")
        self.assertIn("zhòngdà な bug を quèrèn！", res.spoken)
        self.assertNotIn("meeting 、", res.natural)
        self.assertNotIn("quèrèn ！", res.spoken)

    def test_japanese_verb_readings_in_studio_examples(self) -> None:
        for source, reading in [
            ("を飲みながら、", "をのみながら、"),
            ("を買った。", "をかった。"),
            ("飲み物と買い物", "のみものとかいもの"),
        ]:
            with self.subTest(source=source):
                result = convert(source)
                self.assertEqual(result.natural, source)
                self.assertEqual(result.spoken, reading)
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(source)], [("ja", reading)])

    def test_curated_chuu_compounds_preserve_false_friend_modes(self) -> None:
        for source, mode, chinese, pinyin, japanese in [
            ("会議中", "literal", "会议中", "huìyìzhōng", "かいぎちゅう"),
            ("勉強中", "literal", "勉强中", "miǎnqiǎngzhōng", "べんきょうちゅう"),
            ("勉強中", "semantic", "学习中", "xuéxízhōng", "べんきょうちゅう"),
            ("検討中", "literal", "检讨中", "jiǎntǎozhōng", "けんとうちゅう"),
            ("検討中", "semantic", "评估中", "pínggūzhōng", "けんとうちゅう"),
        ]:
            with self.subTest(source=source, mode=mode):
                opts = ConvertOptions(false_friends=mode)
                result = convert(source, opts)
                self.assertEqual((result.natural, result.spoken), (chinese, pinyin))
                self.assertEqual(result.tokens[0].reading_ja, japanese)
                self.assertEqual(
                    [(s.bucket, s.text) for s in to_tts_segments(source + "です。", opts)],
                    [("zh", chinese), ("ja", "です。")],
                )

        self.assertEqual(convert("部屋の中に").spoken, "へやのなかに")

    def test_morning_and_meal_suffixes_preserve_compound_boundaries(self) -> None:
        morning = convert("午前中に")
        self.assertEqual(morning.ruby, "午前中[wǔqiánzhōng]に")
        self.assertEqual(morning.spoken, "wǔqiánzhōng に")
        self.assertEqual(
            [(s.bucket, s.text) for s in to_tts_segments("午前中に")],
            [("zh", "午前中"), ("ja", "に")],
        )
        for stem in ("午前", "朝食", "昼食", "夕食", "夜食"):
            with self.subTest(stem=stem):
                self.assertTrue(convert(stem + "中に").spoken.endswith("zhōng に"))
                self.assertEqual(convert(stem + "中止").tokens[-1].surface, "中止")
                if stem.endswith("食"):
                    self.assertTrue(convert(stem + "後に").spoken.endswith("hòu に"))
                    self.assertEqual(convert(stem + "後半").tokens[-1].surface, "後半")
        self.assertEqual(convert("部屋の中").spoken, "へやのなか")

    def test_meal_nouns_do_not_capture_native_verbs(self) -> None:
        for phrase in ("朝食べた", "昼食べよう", "夜食べないで", "夕食う", "朝食いたい",
                       "昼食った", "夜食ってから", "昼食わない", "夜食える", "昼食おう",
                       "夜食らう", "夜食らった", "夜食らわない", "昼食っといて", "夜食らっちゃった", "昼食らって", "夜食らえば",
                       "朝食む", "昼食んで", "夜食まない", "朝食みながら"):
            with self.subTest(phrase=phrase):
                result = convert(phrase)
                self.assertEqual(result.ruby, phrase)
                self.assertEqual(result.spoken, phrase)
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(phrase)], [("ja", phrase)])
        self.assertEqual(convert("パンは朝食べる。").ruby, "**bread** は朝食べる。")
        self.assertEqual(convert("朝食べたパン").spoken, "朝食べた bread")
        self.assertEqual(lint("朝食べた bread はおいしかった。").zh_hits, 0)
        self.assertEqual(lint("夜食らったパンチが痛い。").zh_hits, 0)
        self.assertEqual(convert("夜食らしい。昼食まで").spoken, "yèshí らしい。zhòushí まで")
        self.assertEqual(lint("昼食を食べる。").zh_hits, 1)
        self.assertEqual(convert("朝食を食べる").spoken, "zhāoshí を食べる")
        self.assertEqual(convert("昼食を食べる").ruby, "昼食[zhòushí]を食べる")
        self.assertEqual(convert("朝食おいしいね！").spoken, "zhāoshí おいしいね！")
        self.assertEqual(convert("昼食いかがですか？").spoken, "zhòushí いかがですか？")
        self.assertTrue(convert("夜食って何？").spoken.startswith("yèshí って"))

    def test_meal_readings_follow_morphemes(self) -> None:
        for surface, spoken in [
            ("朝食", "zhāoshí"), ("昼食", "zhòushí"), ("夕食", "ゆう shí"), ("夜食", "yèshí"),
            ("朝飯", "あさめし"), ("昼飯", "ひるめし"), ("晩飯", "wǎn めし"),
            ("ご飯", "ご fàn"), ("朝ご飯", "あさご fàn"),
            ("昼ご飯", "ひるご fàn"), ("晩ご飯", "wǎn ご fàn"),
        ]:
            with self.subTest(surface=surface):
                self.assertEqual(convert(surface).spoken, spoken)
        self.assertEqual(convert("晩ご飯").ruby, "晚[wǎn]ご饭[fàn]")
        self.assertEqual(convert("晩ご飯", ConvertOptions(mixed="keep-ja")).spoken, "ばんごはん")
        self.assertEqual(
            [(s.bucket, s.text) for s in to_tts_segments("晩ご飯")],
            [("zh", "晚"), ("ja", "ご"), ("zh", "饭")],
        )
        self.assertNotIn("fàn", convert("飯を食べる。").spoken)

    def test_weekdays_and_recipients_keep_native_morphemes(self) -> None:
        for day, reading, pinyin in (
            ("月", "げつ", "yuè"), ("火", "か", "huǒ"), ("水", "すい", "shuǐ"),
            ("木", "もく", "mù"), ("金", "きん", "jīn"), ("土", "ど", "tǔ"), ("日", "にち", "rì"),
        ):
            with self.subTest(day=day):
                word = day + "曜日"
                self.assertEqual(convert(word).ruby, f"{day}曜[{pinyin}yào]日")
                self.assertEqual(convert(word).spoken, f"{pinyin}yào び")
                self.assertEqual(convert(word, ConvertOptions(mixed="keep-ja")).spoken, reading + "ようび")
        for word in ("受取人", "受け取り人", "受取り人"):
            with self.subTest(word=word):
                self.assertEqual(convert(word).spoken, "うけとり rén")
                self.assertEqual(convert(word, ConvertOptions(mixed="keep-ja")).spoken, "うけとりにん")
        literal = ConvertOptions(mixed="literal-on")
        self.assertEqual(convert("受け取り人", literal).spoken, "shòu け qǔ り rén")
        self.assertEqual(convert("受け取りました").spoken, "うけとりました")
        self.assertEqual(convert("人です").spoken, "ひとです")

    def test_receiving_something_before_a_native_word_starting_with_hito(self) -> None:
        for stem in ("受け取り", "受取り", "受取"):
            for word, reading in (("人混み", "ひとごみ"), ("人ごみ", "ひとごみ"),
                                  ("人づて", "ひとづて"), ("人しれず", "ひとしれず"),
                                  ("人差し指", "ひとさしゆび"), ("人通り", "ひとどおり")):
                with self.subTest(stem=stem, word=word):
                    text = stem + word
                    self.assertEqual(convert(text).ruby, text)
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(text)],
                                     [("ja", "うけとり" + reading)])
                    self.assertFalse(lint(stem + "人[rén]" + word[1:] + "です。").passed)
            self.assertEqual(convert(stem + "人用").spoken, "うけとり rén yòng")
            for word in ("人知れず", "人づかい", "人まね", "人となりを知った。", "人でなしと呼ばれた。"):
                self.assertEqual([s.bucket for s in to_tts_segments(stem + word)], ["ja"])
        for text in ("荷物を受け取り人混みの中へ戻った。", "書類を受け取り人差し指でボタンを押した。"):
            self.assertNotIn("人[rén]", convert(text).ruby)

    def test_recipient_boundary_with_following_words_and_literal_annotations(self) -> None:
        for stem, literal in (("受取", "受取[shòuqǔ]"), ("受取り", "受[shòu]取[qǔ]り"),
                              ("受け取り", "受[shòu]け取[qǔ]り")):
            for tail in ("宛てに送る。", "払いです。", "向けの案内です。", "さんです。", "となります。", "となりたい。", "でなければ",
                        "これでいい？", "こちらで合っていますか？", "って誰？", "すらいない。", "あてです。", "です。"):
                with self.subTest(stem=stem, tail=tail):
                    text = stem + "人" + tail
                    self.assertIn("人[rén]", convert(text).ruby)
                    self.assertTrue(convert(text).spoken.startswith("うけとり rén "))
                    self.assertEqual(to_tts_segments(text)[1].text, "人")
                    self.assertTrue(lint(stem + "人[rén]" + tail).passed)
                    self.assertTrue(lint(literal + "人[rén]" + tail).passed)
            for tail in ("混みです。", "知れず。", "差し指です。", "づてに聞く。", "となりを知った。", "でなしと呼ばれた。"):
                bad = "荷物を" + literal + "人[rén]" + tail
                self.assertFalse(lint(bad).passed, bad)
                self.assertFalse(lint(bad.replace("[", "(").replace("]", ")")).passed, bad)

    def test_recipient_and_unlisted_native_compounds_with_okurigana(self) -> None:
        for stem in ("受け取り", "受取り", "受取"):
            for word in ("人任せにした。", "人並みに暮らしたい。", "人嫌い", "人使いが荒い", "人捜しに出た。"):
                with self.subTest(stem=stem, word=word):
                    line = stem + word
                    self.assertNotIn("人[rén]", convert(line).ruby)
                    self.assertEqual([s.bucket for s in to_tts_segments(line)], ["ja"])
                    issues = lint(stem + "人[rén]" + word[1:]).issues
                    self.assertIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in issues})
            for tail in ("宛て", "払い", "向け", "控え", "扱い", "持ち", "渡し", "選び", "ご本人",
                         "を確認する", "書いてね", "決めてね", "教えてね", "選んでね", "間違えた"):
                with self.subTest(stem=stem, tail=tail):
                    self.assertIn("人[rén]", convert(stem + "人" + tail).ruby)
                    issues = lint(stem + "人[rén]" + tail).issues
                    self.assertNotIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in issues})

    def test_recipient_before_an_action_with_no_particle(self) -> None:
        for stem in ("受け取り", "受取り", "受取"):
            for verb in ("確認しといてね。", "変更しといてね。", "書いといてね。", "決めといてね。",
                         "選んどいてね。", "書くの？", "選ぶよ", "決めるよ", "教えといて", "探してね",
                         "変えとこう", "書かなきゃ", "決まった？", "選ぼう", "覚えてる？",
                         "取り消してね", "受け付けたよ"):
                with self.subTest(stem=stem, verb=verb):
                    line = stem + "人" + verb
                    result = convert(line)
                    self.assertTrue(result.spoken.startswith("うけとり rén "))
                    self.assertEqual(to_tts_segments(line)[1].bucket, "zh")
                    self.assertTrue(lint(result.ruby).passed, result.ruby)
            line = stem + "人確認しといてね。"
            self.assertEqual(convert(line).spoken, "うけとり rén quèrèn しといてね。")
            self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)],
                             [("ja", "うけとり"), ("zh", "人确认"), ("ja", "しといてね。")])
            self.assertTrue(lint(stem + "人[rén]确认[quèrèn]しといてね。").passed)

    def test_helping_a_recipient_is_distinct_from_the_noun_hito_dasuke(self) -> None:
        for stem in ("受取", "受取り", "受け取り"):
            for tail in ("てあげて。", "られますか？", "出して。", "だして。", "起こす。", "合った。",
                         "るよ。", "なかった。", "にくい。", "といてね。", "よう！"):
                for particle in ("", "を"):
                    with self.subTest(stem=stem, tail=tail, particle=particle):
                        line = stem + "人" + particle + "助け" + tail
                        result = convert(line)
                        self.assertEqual(result.spoken, "うけとり rén " + particle + "たすけ" + tail)
                        self.assertEqual(result.ruby, stem + "人[rén]" + particle + "助け" + tail)
                        self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)],
                                         [("ja", "うけとり"), ("zh", "人"), ("ja", particle + "たすけ" + tail)])
                        self.assertTrue(lint(result.ruby).passed)
                        self.assertFalse(lint(result.ruby.replace("[rén]", "[rěn]")).passed)
            for tail in ("助けをした。", "助けになった。", "助けしてる。", "だすけのつもり。", "まねしてるよ。", "騒がせな話。"):
                with self.subTest(stem=stem, noun=tail):
                    line = stem + "人" + tail
                    self.assertTrue(convert(line).spoken.startswith("うけとりひと"))
                    self.assertFalse(lint(stem + "人[rén]" + tail).passed)
            for action in ("探し出して。", "さがしだして。", "助けに来て。", "助けねば。", "まねてみた。", "騒がせないで。", "さわがせた。", "まかせてね。", "たすけてね。"):
                self.assertIn("人[rén]", convert(stem + "人" + action).ruby)
        self.assertTrue(convert("荷物を受け取り人助けをした。").spoken.endswith("うけとりひとだすけをした。"))
        self.assertEqual(convert("人助け").spoken, "ひとだすけ")

    def test_plain_person_before_help_and_voiced_noun(self) -> None:
        for prefix in ("この", "その", "あの", "困っている"):
            for particle in ("", "を"):
                for ending in ("てください！", "てあげて。", "たい。", "られませんか？", "に来たよ。", "出して！", "出そう。"):
                    with self.subTest(prefix=prefix, particle=particle, ending=ending):
                        line = prefix + "人" + particle + "助け" + ending
                        result = convert(line)
                        spoken = prefix + "ひと" + particle + "たすけ" + ending
                        self.assertEqual(result.spoken, spoken)
                        self.assertEqual(result.ruby, line)
                        self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)], [("ja", spoken)])
                        self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
        for tail in ("をした。", "になった。", "です。", "してる。", "ってなに？"):
            self.assertEqual(convert("人助け" + tail).spoken, "ひとだすけ" + tail)
        for tail in ("だそうです。", "だそうだ。", "だそうな。", "だそうなんです。", "だそうで、", "だしまた"):
            line = "彼の趣味は人助け" + tail
            self.assertTrue(convert(line).spoken.endswith("ひとだすけ" + tail))
            self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとだすけ" + tail))
            self.assertFalse(lint("受け取り人[rén]助け" + tail).passed)
        for tail in ("だそうよ。", "だそうね。", "だそうよね。", "だそう。", "だそうですよ。"):
            line = "彼の趣味は人助け" + tail
            self.assertTrue(convert(line).spoken.endswith("ひとだすけ" + tail))
            self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとだすけ" + tail))
        for tail in ("出そう。", "だそう！", "だそうか？", "だそうよ。", "だそうね。", "だそうとした。", "だそっか？", "だしました。"):
            line = "この人助け" + tail
            self.assertEqual(convert(line).spoken, "このひとたすけ" + tail)
            self.assertTrue(lint("受け取り人[rén]助け" + tail).passed)
        line = "この人助けて。受取人助けて。人助けをした。"
        self.assertEqual(convert(line).spoken, "このひとたすけて。うけとり rén たすけて。ひとだすけをした。")
        self.assertTrue(lint(convert(line).ruby).passed)

    def test_help_invitation_after_a_description_of_the_person(self) -> None:
        for prefix in ("あそこにいる", "目の前の", "泣きそうな", "おぼれかけた", "助けを求める", "倒れていた",
                       "水に落ちた", "困った", "声を上げて叫ぶ", "向こうの", "泳げない", "まずは目の前の"):
            for tail in ("だそう。", "だそうよ。", "だそうね。"):
                with self.subTest(prefix=prefix, tail=tail):
                    line = prefix + "人助け" + tail
                    explicit = prefix + "人を助け" + tail
                    spoken = convert(line).spoken
                    self.assertTrue(spoken.endswith("ひとたすけ" + tail))
                    self.assertEqual(spoken, convert(explicit).spoken.replace("ひとをたすけ", "ひとたすけ"))
                    self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとたすけ" + tail))
                    self.assertFalse(lint(prefix + "人[rén]助け" + tail).passed)
        for prefix in ("", "彼の趣味は", "それは彼の", "これはただの", "あれは立派な", "彼の趣味はちょっとした", "趣味は小さな"):
            self.assertTrue(convert(prefix + "人助けだそうよ。").spoken.endswith("ひとだすけだそうよ。"))

    def test_reported_help_follows_its_clause_not_a_character_limit(self) -> None:
        for prefix in ("これはお金をかけずにできる", "これは、道具もお金もかけずに誰でもできる",
                       "それは時間をかけずに、遠くからでも無理なくできる",
                       "彼の趣味は週末に仲間と集まって街で続けている",
                       "これは1,000円から誰でも始められる", "これは以前からやっていて、今でも続けている",
                       "これは毎日遠くからでも仲間と一緒に行える", "これはこれからも無理なく続けられる",
                       "これはスマホがあれば今すぐ始められる", "これは遠くから仲間と続けている",
                       "これは" + "とても" * 20 + "小さな"):
            with self.subTest(prefix=prefix):
                line = prefix + "人助けだそうよ。"
                self.assertTrue(convert(line).spoken.endswith("ひとだすけだそうよ。"))
                self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとだすけだそうよ。"))
                self.assertFalse(lint(prefix + "人[rén]助けだそうよ。").passed)
        for prefix in ("これは何？", "これは別の話だ。", "これは終わり、", "仕事が終わったら、",
                       "これが終わったら", "それはともかく", "これは後でいいから",
                       "それは無理だよ！", "これは見本\n", "これは「", "彼の趣味は人助けだそうよ。"):
            line = prefix + "あそこにいる人助けだそうよ。"
            self.assertTrue(convert(line).spoken.endswith("ひとたすけだそうよ。"))
            self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとたすけだそうよ。"))

    def test_prior_topic_cannot_relabel_the_recipient_in_a_rescue_request(self) -> None:
        for prefix in ("これが終わればまずは", "これは後回しにして、まずは", "これが済めば", "それはさておき、",
                       "これは終わったので", "これは片付いたから", "これは終わったんだから", "それが済んだら"):
            for stem in ("受取", "受取り", "受け取り"):
                for particle in ("", "を"):
                    with self.subTest(prefix=prefix, stem=stem, particle=particle):
                        line = prefix + stem + "人" + particle + "助けだそうよ。"
                        result = convert(line)
                        self.assertTrue(result.spoken.endswith("うけとり rén " + particle + "たすけだそうよ。"))
                        self.assertIn("人[rén]", result.ruby)
                        self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)[-2:]],
                                         [("zh", "人"), ("ja", particle + "たすけだそうよ。")])
                        self.assertTrue(lint(result.ruby).passed)
                        self.assertFalse(lint(result.ruby.replace("rén", "rěn")).passed)
            for person in ("この人", "目の前の人", "あそこにいる人", "助けを求める人"):
                self.assertTrue(convert(prefix + person + "助けだそうよ。").spoken.endswith("ひとたすけだそうよ。"))

    def test_naradeha_keeps_the_topic_but_a_real_conditional_ends_it(self) -> None:
        for prefix in ("これは彼ならではの", "これは彼ならではの発想で続けている",
                       "それは学生ならではの方法で行う", "彼ならではの"):
            for tail in ("だそうよ。", "だそうね。"):
                line = prefix + "人助け" + tail
                self.assertTrue(convert(line).spoken.endswith("ひとだすけ" + tail))
                self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとだすけ" + tail))
        for prefix in ("これが最後の機会なら", "これが最後の機会ならば", "これは彼ならではの仕事だけど"):
            line = prefix + "助けを求める人助けだそうよ。"
            self.assertTrue(convert(line).spoken.endswith("ひとたすけだそうよ。"))
            self.assertTrue(to_tts_segments(line)[-1].text.endswith("ひとたすけだそうよ。"))

    def test_particle_toka_and_contracted_te_oku(self) -> None:
        self.assertTrue(convert("彼の趣味は人助けとかなんだって。").spoken.endswith("ひとだすけとかなんだって。"))
        self.assertTrue(convert("人助けとかなら私にもできる。").spoken.startswith("ひとだすけとかなら"))
        for ending in ("とか。", "とかね。", "とかなら", "とかなあ。", "とかなんですか？", "とかせずに",
                       "とこの仕事", "とくらべる", "とこういう活動", "とこういった話", "といたわり", "とけんか"):
            self.assertTrue(convert("人助け" + ending).spoken.startswith("ひとだすけ"))
            self.assertTrue(to_tts_segments("人助け" + ending)[0].text.startswith("ひとだすけ"))
            for word in ("人助け", "人探し"):
                self.assertNotIn("人[rén]", convert("受け取り" + word + ending).ruby)
        self.assertEqual(convert("人助けとかな。").spoken, "ひとだすけとかな。")
        self.assertEqual(convert("人助けとかねぇ。").spoken, "ひとだすけとかねぇ。")
        self.assertEqual(convert("この人助けとかねえ。").spoken, "このひとたすけとかねえ。")
        for ending in ("とかなきゃ。", "とかないと。", "とかなくて", "とかなければ", "とかねば", "とかな！", "とけそう？", "とくには",
                       "とかんと。", "とかなあかん。", "とかねえと。", "ときたい。", "ときます。", "といた。", "といてね。", "とくよ。", "とけば", "とこう。", "とこっか？"):
            with self.subTest(ending=ending):
                self.assertEqual(convert("この人助け" + ending).spoken, "このひとたすけ" + ending)
                line = "受取人助け" + ending
                self.assertEqual(convert(line).spoken, "うけとり rén たすけ" + ending)
                self.assertEqual(to_tts_segments(line)[-1].text, "たすけ" + ending)
                self.assertTrue(lint("受取人[rén]助け" + ending).passed)
                self.assertIn("人[rén]", convert("受取人探し" + ending).ruby)

    def test_noun_particle_ni_and_verb_continuations(self) -> None:
        for line in ("趣味の人助けに来た。", "彼の人助けに行こう。", "いつもの人助けにきた。", "人助けにくわしい。",
                     "人助けにくたびれた。", "人助けにいくら使った？", "人助けにきたいしている。"):
            self.assertIn("ひとだすけ", convert(line).spoken, line)
            self.assertTrue(any("ひとだすけ" in s.text for s in to_tts_segments(line)), line)
        for tail in ("に行く。", "に来た。", "に来ちゃった。", "にきた。", "にきたい。", "にいこう。",
                     "にくい。", "にくければ", "にくそう。", "にくかった。"):
            with self.subTest(tail=tail):
                self.assertTrue(convert("困っている人助け" + tail).spoken.endswith("ひとたすけ" + tail))
                for stem in ("受取", "受取り", "受け取り"):
                    line = stem + "人助け" + tail
                    self.assertEqual(convert(line).spoken, "うけとり rén たすけ" + tail)
                    self.assertEqual(to_tts_segments(line)[-1].text, "たすけ" + tail)
                    self.assertTrue(lint(stem + "人[rén]助け" + tail).passed)
                    self.assertIn("人[rén]", convert(stem + "人探し" + tail).ruby)
        self.assertFalse(lint("受け取り人[rén]助けにくわしい。").passed)

    def test_kana_motion_verbs_before_another_word(self) -> None:
        for tail in ("にいくつもりです。", "にいくべきだ。", "にくるはずです。", "にくるまで待って。",
                     "にくるまい。", "にくるまいし。", "にくるまいと", "にくるまえに。", "にくるつもり？", "にいくしかない。", "にくるしかない。", "にいくらしい。",
                     "に来るの？", "に来んの？", "に行きゃいい。", "にくんの？", "にこんの？", "にこれる？", "にこねえ？"):
            for recipient in ("受取人", "受取り人", "受け取り人"):
                for verb in ("助け", "探し", "さがし"):
                    with self.subTest(recipient=recipient, verb=verb, tail=tail):
                        line = recipient + verb + tail
                        explicit = recipient + "を" + verb + tail
                        speech = convert(explicit).spoken.replace(" rén を", " rén ")
                        self.assertEqual(convert(line).spoken, speech)
                        self.assertEqual([s.text for s in to_tts_segments(line)], ["うけとり", "人", speech.split(" rén ")[1]])
                        self.assertIn("人[rén]", convert(line).ruby)
                        self.assertTrue(lint(recipient + "[rén]" + verb + tail).passed)
        for tail in ("にいくつも", "にいくら使った？", "にくるまを出した。", "にくるしむ。", "にくるしかった。", "にこんなに"):
            self.assertTrue(convert("人助け" + tail).spoken.startswith("ひとだすけ"))

    def test_wheelchair_does_not_start_a_motion_verb(self) -> None:
        for tail in ("にくるまいすを使う。", "にくるまいすが必要だ。", "にくるまイスを届けた。"):
            self.assertTrue(convert("人助け" + tail).spoken.startswith("ひとだすけ"))
            for stem in ("受取", "受取り", "受け取り"):
                line = "荷物を" + stem + "人助け" + tail
                self.assertIn("うけとりひとだすけ", convert(line).spoken)
                self.assertTrue(any("うけとりひとだすけ" in s.text for s in to_tts_segments(line)))
                self.assertNotIn("人[rén]", convert(line).ruby)
                self.assertFalse(lint(line.replace("人", "人[rén]")).passed)

    def test_receiving_then_an_independent_person_without_a_comma(self) -> None:
        for stem in ("受け取り", "受取り"):
            for obj, tail in (("荷物", "を助けた。"), ("手紙", "の優しさを知った。"),
                              ("本", "の気持ちを考えた。"), ("地図", "に道を聞いた。")):
                left = obj + "を" + stem
                line = left + "人" + tail
                spaced = left + "、人" + tail
                self.assertEqual(convert(line).spoken, convert(spaced).spoken.replace("、", ""))
                self.assertIn("うけとりひと", convert(line).spoken)
                self.assertTrue(any("うけとりひと" in s.text for s in to_tts_segments(line)))
                self.assertFalse(lint(left + "人[rén]" + tail).passed)
        for line in ("受け取り人を確認した。", "受け取り人の名前を聞いた。", "荷物を受け取り人に渡した。",
                     "荷物を受け取り人の家に届けた。", "荷物を受け取り人に渡し、手紙を読んだ。"):
            self.assertIn("人[rén]", convert(line).ruby)
            self.assertTrue(lint(convert(line).ruby).passed)

    def test_modified_object_after_receiving_a_map(self) -> None:
        for stem in ("受け取り", "受取り"):
            for obj in ("駅の場所", "駅までの道", "駅への行き方", "近くの店", "いちばん近い出口",
                        "駅から港までの行き方", "駅に行く方法", "バスの乗り方", "手紙の送り方"):
                line = "地図を" + stem + "人に" + obj + "を聞いた。"
                spaced = line.replace("人に", "、人に")
                self.assertEqual(convert(line).spoken, convert(spaced).spoken.replace("、", ""), line)
                self.assertIn("うけとりひとに", convert(line).spoken)
                self.assertTrue(any("うけとりひとに" in s.text for s in to_tts_segments(line)))
                self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
            for tail in ("に渡し手紙を送った。", "に渡して領収書をもらった。", "に届けたら連絡をください。",
                         "に送った後で箱を捨てた。", "に渡すことを伝えた。", "の家へ届けて手紙を読んだ。",
                         "に渡した。駅の場所を聞いた。", "に渡してから手紙を読んだ。"):
                line = "荷物を" + stem + "人" + tail
                self.assertIn("人[rén]", convert(line).ruby, line)
                self.assertTrue(lint(line.replace("人", "人[rén]")).passed, line)

    def test_kana_iku_can_start_an_independent_word(self) -> None:
        for tail in ("にいくじが必要だ。", "にいくばくかのお金を使った。", "にいくぶん慣れた。",
                     "にいくども参加した。", "にいくにんもの大人が来た。"):
            for prefix in ("", "荷物を受け取り"):
                line = prefix + "人助け" + tail
                self.assertIn("ひとだすけ", convert(line).spoken)
                self.assertTrue(any("ひとだすけ" in s.text for s in to_tts_segments(line)))
                self.assertFalse(lint(prefix + "人[rén]助け" + tail).passed)
        for tail in ("にいくじかんだ。", "にいくじゅんびをする。", "にいくじゃん。", "にいくつもり。", "にいくどころじゃない。"):
            self.assertEqual(convert("受取人助け" + tail).spoken, "うけとり rén たすけ" + tail)

    def test_native_person_nouns_before_rashii_and_mitai(self) -> None:
        for stem in ("受け取り", "受取り", "受取"):
            for noun in ("人さらい", "人探し", "人さがし", "人違い", "人あしらい", "人任せ", "人でなし"):
                for ending in ("らしい男から逃げた。", "らしくない。", "みたいな仕事を始めた。", "みたくない。", "っぽい。"):
                    line = "荷物を" + stem + noun + ending
                    self.assertNotIn("人[rén]", convert(line).ruby, line)
                    self.assertFalse(any(s.bucket == "zh" and s.text == "人" for s in to_tts_segments(line)))
                    self.assertFalse(lint(line.replace("人", "人[rén]")).passed, line)
            for verb in ("探してね。", "探した。", "探したい。", "違います。", "さがしながら", "探し続ける。",
                         "探しまわる。", "探し当てた。", "探し求めて。", "探しつづけた。"):
                self.assertIn("人[rén]", convert(stem + "人" + verb).ruby)

    def test_compound_predicate_after_an_omitted_recipient_particle(self) -> None:
        for form in ("受取人", "受取り人", "受け取り人"):
            for stem in ("探し", "さがし"):
                for tail in ("つかれた。", "あるいたよ。", "あぐねている。", "疲れました。", "歩いた。", "あぐねた。",
                             "まどった。", "わびていた。", "つかれない。", "つかれるよ。", "歩きます。", "あきた。"):
                    line = form + stem + tail
                    expected = convert(form + "を" + stem + tail).spoken.replace(" rén を", " rén ")
                    self.assertEqual(convert(line).spoken, expected, line)
                    self.assertEqual([s.text for s in to_tts_segments(line)][:2], ["うけとり", "人"])
                    self.assertTrue(lint(form + "[rén]" + stem + tail).passed)
                for tail in ("みたいだった。", "らしくなった。", "をしている。", "してみた。", "に疲れた。",
                             "にあきた。", "のためだ。", "だってできる。", "するつもり。", "までした。", "ごっこをした。", "ばっかりしてた。"):
                    self.assertNotIn("人[rén]", convert("荷物を" + form + stem + tail).ruby)

    def test_object_with_an_apparent_conditional_inside_a_word(self) -> None:
        for stem in ("受け取り", "受取り"):
            left = "荷物を" + stem
            for obj in ("だらしなさ", "だらしないところ", "たらい回し", "いたらなさ", "あたたかさ"):
                line = left + "人の" + obj + "を知った。"
                other = line.replace("人の", "、人の")
                self.assertEqual(convert(line).spoken, convert(other).spoken.replace("、", ""), line)
                self.assertIn("うけとりひとの", convert(line).spoken)
                self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
            for tail in ("に渡したら電話をください。", "に送ったので伝票を捨てた。", "に届けたあと手紙を読んだ。"):
                self.assertIn("人[rén]", convert(left + "人" + tail).ruby)

    def test_productive_compounds(self) -> None:
        for source, simple, reading in READING_CASES["compounds"]:
            for word in (source, simple):
                with self.subTest(word=word):
                    line = word + "です。"
                    self.assertEqual(convert(line).spoken, reading + " です。")
                    self.assertEqual(convert(line).ruby, simple + "[" + reading + "]です。")
                    self.assertEqual(to_tts_segments(line)[0].text, simple)
                    self.assertFalse(lint(word + "[" + reading + "]です。").issues)
        for tail in READING_CASES["rikimu"]:
            line = "審査力" + tail
            with self.subTest(line=line):
                result = convert(line)
                self.assertEqual([t.surface for t in result.tokens[:2]], ["審査", "力"])
                self.assertTrue(result.ruby.startswith("审查[shěnchá]力[lì]"))
                self.assertTrue(lint(result.ruby).passed)
                self.assertFalse(lint("審査力[shěnchálì]" + tail).passed)
                self.assertTrue(convert("力" + tail).spoken.startswith("lì "))
        self.assertEqual(convert("力を抜いて。").ruby, "力を抜いて。")
        self.assertIn("审查力[shěnchálì]", convert("審査力を高める。").ruby)
        for line, reading in READING_CASES["methods"]:
            with self.subTest(line=line):
                result = convert(line)
                self.assertIn(reading, result.spoken)
                self.assertTrue(any(reading in s.text for s in to_tts_segments(line)))
                self.assertTrue(lint(result.ruby).passed, result.ruby)
                index = line.index("方") + 2
                self.assertFalse(lint(line[:index] + "[fāng]" + line[index:]).passed)
        for word, reading in READING_CASES["native"]:
            self.assertTrue(convert(word).spoken.endswith(reading), word)
            if "見" in word and "服" in word:
                ruby = convert(word).ruby
                self.assertTrue(lint(ruby).passed, ruby)
                for stem in ("見", "见"):
                    self.assertFalse(lint(ruby.replace("見", stem + "[jiàn]")).passed, word)
            if word.startswith("今") and word.endswith("。"):
                self.assertTrue(lint(convert(word).ruby).passed, word)
        for prefix in ("郵便", "新聞"):
            line = prefix + "配達人に電話した。"
            self.assertIn("配达人[pèidárén]", convert(line).ruby, line)
            self.assertTrue(lint(convert(line).ruby).passed, line)

    def test_title_boundary_uses_active_native_lexicon(self) -> None:
        entry = {"surface": "長話", "reading": "ながばなし", "kind": "kun_compound"}
        with tempfile.TemporaryDirectory() as tmp:
            custom = Path(tmp) / "override.json"
            custom.write_text(json.dumps({"jukujikun_kun": [entry]}), encoding="utf-8")
            lex = Lexicon.load(override_path=custom)
        for script in ("simplified", "shinjitai"):
            opts = ConvertOptions(script=script)
            result = convert("審査員長話をしすぎたね。", opts, lex)
            self.assertIn("shěncháyuán ながばなしを", result.spoken)
            self.assertTrue(lint(result.ruby, lex).passed)
            title = convert("審査員長", opts, lex).ruby
            self.assertFalse(lint(title + "話をしすぎたね。", lex).passed)
            self.assertTrue(lint(title + "は長話をした。", lex).passed)

    def test_boundaries_without_particles(self) -> None:
        for line, native in READING_CASES["carve"]:
            for script in ("simplified", "shinjitai"):
                with self.subTest(line=line, script=script):
                    opts = ConvertOptions(script=script)
                    result = convert(line, opts)
                    self.assertIn("とききざ" if native else "shíkè", result.spoken)
                    self.assertEqual(any("とききざ" in t.text and t.bucket == "ja"
                                         for t in to_tts_segments(line, opts)), native)
                    self.assertTrue(lint(result.ruby).passed, result.ruby)
                    if native:
                        self.assertFalse(any(i.span == "時刻" for i in lint(line).issues))
                    else:
                        self.assertTrue(any(t.bucket == "zh" and t.text.endswith("时刻")
                                            for t in to_tts_segments(line, opts)))
                        self.assertIn(("時刻" if script == "shinjitai" else "时刻") + "[shíkè]", result.ruby)
                    for spelling in ("時刻", "时刻"):
                        annotated = line.replace("時刻", spelling + "[shíkè]")
                        self.assertEqual(lint(annotated).passed, not native, annotated)
        for prefix in ("", "南極", "海洋"):
            for script in ("simplified", "shinjitai"):
                line = prefix + "調査船で働いています。"
                opts = ConvertOptions(script=script)
                result = convert(line, opts)
                self.assertIn("船[chuán]", result.ruby)
                self.assertTrue(any(s.bucket == "zh" and "调查船" in s.text for s in to_tts_segments(line, opts)))
                self.assertTrue(lint(result.ruby).passed, result.ruby)
                self.assertFalse(lint(result.ruby.replace("船[chuán]", "船[chuǎn]")).passed)
        for topic in ("社員旅行", "社員旅行は", "海外旅行", "修学旅行"):
            for script in ("simplified", "shinjitai"):
                line = topic + "船で行く？それとも飛行機で行く？"
                opts = ConvertOptions(script=script)
                result = convert(line, opts)
                self.assertIn("ふねで", result.spoken)
                self.assertIn("船で", result.ruby)
                self.assertTrue(any(s.bucket == "ja" and "ふねで" in s.text for s in to_tts_segments(line, opts)))
                self.assertTrue(lint(result.ruby).passed, result.ruby)
                self.assertFalse(lint(result.ruby.replace("船", "船[chuán]")).passed)
        for noun, case, predicate, alias, py in READING_CASES["bare_verbs"]:
            for particle in ("", case):
                line = noun + particle + predicate
                for script in ("simplified", "shinjitai"):
                    with self.subTest(line=line, script=script):
                        opts = ConvertOptions(script=script)
                        result = convert(line, opts)
                        self.assertIn(particle + predicate, result.natural)
                        self.assertIn(particle + predicate, result.ruby)
                        self.assertIn(particle + predicate[:2], result.spoken)
                        self.assertTrue(any(s.bucket == "ja" and s.text.startswith(particle + predicate[:2])
                                            for s in to_tts_segments(line, opts)))
                        self.assertTrue(lint(result.ruby).passed, result.ruby)
                        for stem in (predicate[0], alias):
                            bad = result.ruby.removesuffix(predicate) + f"{stem}[{py}]" + predicate[1:]
                            self.assertFalse(lint(bad).passed, bad)
        for line, spoken, ruby in READING_CASES["boundaries"]:
            with self.subTest(line=line):
                result = convert(line)
                self.assertIn(spoken, result.spoken)
                self.assertIn(ruby, result.ruby)
                self.assertTrue(lint(result.ruby).passed, result.ruby)
                if line.startswith("審査員数"):
                    for count in ("審査員数", "审查员数"):
                        marked = count + "[shěncháyuánshù]" + line[4:]
                        self.assertEqual(lint(marked).passed, "yuánshù" in spoken, marked)
                if line.startswith("審査員長"):
                    for title in ("審査員長", "审查员长"):
                        marked = title + "[shěncháyuánzhǎng]" + line[4:]
                        self.assertEqual(lint(marked).passed, "zhǎng" in spoken, marked)
                if not ruby:
                    stem, reading = ("力", "lì") if "力" in line else ("量", "liàng")
                    self.assertFalse(lint(line.replace(stem, f"{stem}[{reading}]")).passed)
                    self.assertFalse(any(stem in t.text and t.bucket == "zh" for t in to_tts_segments(line)))

    def test_departure_point_and_quoted_timetable(self) -> None:
        for line, verb in READING_CASES["departures"]:
            for script in ("simplified", "shinjitai"):
                with self.subTest(line=line, script=script):
                    opts = ConvertOptions(script=script)
                    result = convert(line, opts)
                    self.assertIn("yìrì たって" if verb else "yìrìfā って", result.spoken)
                    self.assertTrue(lint(result.ruby).passed, result.ruby)
                    noun = "翌日发" if script == "simplified" else "翌日発"
                    self.assertIn("翌日[yìrì]発って" if verb else noun + "[yìrìfā]って", result.ruby)
                    parts = [(s.bucket, s.text) for s in to_tts_segments(line, opts)]
                    # Mandarin TTS always receives simplified text, independent of display.
                    # Adjacent Mandarin words share one voice segment.
                    prefix = "结局" if "結局翌日" in line else ""
                    self.assertIn(("zh", prefix + ("翌日" if verb else "翌日发")), parts)
                    self.assertTrue(any(b == "ja" and v.startswith("たって" if verb else "って") for b, v in parts))
                    annotated = result.ruby.replace("翌日[yìrì]発", noun + "[yìrìfā]")
                    self.assertEqual(lint(annotated).passed, not verb, annotated)

    def test_inflected_or_independent_kana(self) -> None:
        for word, spoken, surface, py, tails in READING_CASES["phrases"]:
            for tail in tails:
                with self.subTest(word=word, tail=tail):
                    line = word + tail
                    result = convert(line)
                    self.assertTrue(result.spoken.startswith(spoken), result.spoken)
                    if word in ("報告書", "注文書", "翌日発"):
                        self.assertEqual(lint(convert(word).ruby + tail).passed, surface == word)
                    if word == "報告書" and tail.startswith("いち"):
                        self.assertTrue(result.natural.startswith("报告書" if surface == "報告" else "报告书"))
                        self.assertEqual(to_tts_segments(line)[1].text[:1], "か" if surface == "報告" else "い")
                    self.assertTrue(lint(surface + "[" + py + "]" + line[len(surface):]).passed)
                    self.assertEqual(to_tts_segments(line)[0].text, convert(surface).natural)
                    if word != surface:
                        self.assertFalse(lint(word + "[" + convert(word).spoken + "]" + tail).passed)

    def test_activity_and_role_after_receiving(self) -> None:
        for line in READING_CASES["help"]:
            with self.subTest(line=line):
                self.assertIn("ひとたすけ", convert(line).spoken)
                self.assertTrue(any("ひとたすけ" in part.text for part in to_tts_segments(line)))
        for line in READING_CASES["activity"]:
            with self.subTest(line=line):
                self.assertIn("ひとだすけ", convert(line).spoken)
                self.assertTrue(any("ひとだすけ" in part.text for part in to_tts_segments(line)))
                self.assertFalse(lint(line.replace("人", "人[rén]", 1)).passed)
        for stem in ("受取", "受取り", "受け取り"):
            for tail in READING_CASES["role"]:
                line = stem + "人" + tail
                with self.subTest(line=line):
                    self.assertTrue(convert(line).spoken.startswith("うけとり rén "))
                    self.assertEqual(to_tts_segments(line)[1].text, "人")
                    self.assertTrue(lint(stem + "人[rén]" + tail).passed)
                    self.assertTrue(lint(convert(line).ruby).passed, convert(line).ruby)
                    self.assertFalse(lint(stem + "人[rěn]" + tail).passed)
            for tail in ("でなしと呼ばれた。", "でなしになった。", "でなしに会った。"):
                self.assertIn("うけとりひとでなし", convert(stem + "人" + tail).spoken)

    def test_independent_clause_after_receiving(self) -> None:
        for line, recipient in READING_CASES["modified"]:
            with self.subTest(line=line):
                result = convert(line)
                self.assertEqual("人[rén]" in result.ruby, recipient)
                marked = result.ruby if recipient else result.ruby.replace("人", "人[rén]", 1)
                self.assertEqual(lint(marked).passed, recipient)
                raw = lint(line.replace("人", "人[rén]", 1))
                self.assertEqual(any(issue.code == "WRONG_JUKUJIKUN_PINYIN" for issue in raw.issues), not recipient)
                self.assertEqual(any("うけとりひと" in s.text for s in to_tts_segments(line)), not recipient)
        for key in ("independent", "recipient"):
            recipient = key == "recipient"
            for stem in ("受け取り", "受取り"):
                for tail in READING_CASES[key]:
                    line = "手紙を" + stem + "人" + tail
                    with self.subTest(line=line):
                        self.assertEqual("人[rén]" in convert(line).ruby, recipient)
                        self.assertEqual(lint(line.replace("人", "人[rén]")).passed, recipient)
                        self.assertEqual("うけとりひと" in to_tts_segments(line)[0].text, not recipient)
                        if not recipient:
                            other = line.replace("人", "、人")
                            self.assertEqual(convert(line).spoken, convert(other).spoken.replace("、", ""))
                            self.assertFalse(lint(convert(line).ruby.replace("人", "人[rén]", 1)).passed)

    def test_delivery_terms_preserve_onyomi_suffixes(self) -> None:
        for term, simple, py in (("配達", "配达", "pèidá"), ("配送", "配送", "pèisòng"), ("発送", "发送", "fāsòng"),
                                 ("転送", "转送", "zhuǎnsòng"), ("郵送", "邮送", "yóusòng"), ("送付", "送付", "sòngfù")):
            for suffix, zh, reading, tail in (("料", "料", "liào", "を確認してください。"), ("費", "费", "fèi", "は？"),
                                              ("員", "员", "yuán", "が来た。"), ("中", "中", "zhōng", "です。"),
                                              ("後", "后", "hòu", "に連絡してください。"), ("時", "时", "shí", "に確認します。")):
                for word in (term + suffix, simple + zh):
                    line = word + tail
                    result = convert(line)
                    self.assertTrue(result.spoken.startswith(py + reading + " "), (line, result.spoken))
                    self.assertTrue(result.ruby.startswith(simple + zh + "[" + py + reading + "]"), line)
                    self.assertTrue(lint(result.ruby).passed, line)
                    self.assertEqual(to_tts_segments(line)[0].text, simple + zh)
                    kanji = convert(word + "です。", ConvertOptions(script="shinjitai")).ruby
                    self.assertNotIn("SHINJITAI_UNANNOTATED_KANGO", {i.code for i in lint(kanji).issues}, kanji)
            self.assertEqual(convert(term + "費や配送費").spoken, py + "fèi や pèisòngfèi")
            self.assertEqual(convert(term + "数えて").spoken, py + " かぞえて")
            for native, reading in (("先", "さき"), ("元", "もと"), ("の後", "のあと"), ("の時", "のとき")):
                line = term + native + "です。"
                self.assertEqual(convert(line).spoken, py + " " + reading + "です。", line)
            for longer in ("中止", "後半", "時間", "料金", "費用"):
                self.assertIn(longer, [t.surface for t in convert(term + longer + "です。").tokens])
        self.assertEqual(convert("部屋の中、その時").spoken, "へやのなか、そのとき")

    def test_clock_noun_after_a_delivery_verb_is_not_a_clause_link(self) -> None:
        for stem in ("受け取り", "受取り"):
            for verb in ("送る", "渡す", "渡した", "届ける", "転送した", "郵送する"):
                left = "手紙を" + stem
                for noun in ("時計", "腕時計", "時刻表", "時代物", "時間割", "前売り券", "後輩の手紙"):
                    line = left + "人に" + verb + noun + "を見た。"
                    other = line.replace("人に", "、人に")
                    self.assertEqual(convert(line).spoken, convert(other).spoken.replace("、", ""), line)
                    self.assertIn("うけとりひと", convert(line).spoken)
                    self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
                when = left + "人に" + verb + "時に伝票を見せた。"
                self.assertIn("人[rén]", convert(when).ruby, when)
                self.assertTrue(lint(convert(when).ruby).passed)
        self.assertIn("うけとりひとに送るとけいを", convert("手紙を受け取り人に送る時計を修理した。").spoken)

    def test_delivery_can_modify_the_second_object(self) -> None:
        for stem in ("受け取り", "受取り"):
            left = "荷物を" + stem
            for marker in ("の", "に"):
                for verb in ("渡す", "渡した", "送る", "送った", "届けた", "預ける", "郵送した", "わたした", "送ってくれた", "送る予定の"):
                    line = left + "人" + marker + verb + "手紙を読んだ。"
                    spaced = left + "、人" + marker + verb + "手紙を読んだ。"
                    self.assertEqual(convert(line).spoken, convert(spaced).spoken.replace("、", ""), line)
                    self.assertIn("うけとりひと", convert(line).spoken)
                    self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
            for tail in ("に送ったので伝票を捨てた。", "の家へ渡しに行って手紙を読んだ。", "に渡す前に手紙を入れた。",
                         "に送ることを伝えた。", "に発送する前に箱を見た。",
                         "に郵送した直後に電話をした。", "に转送した直后に电话をした。", "の家に届けたら手紙を読んだ。", "に送ってくれたので礼を言った。"):
                line = left + "人" + tail
                self.assertIn("人[rén]", convert(line).ruby, line)
                self.assertTrue(lint(line.replace("人", "人[rén]")).passed, line)
                self.assertTrue(lint(convert(line).ruby).passed, line)
        for verb, reading in (("配達", "pèidá"), ("配送", "pèisòng"), ("送付", "sòngfù"),
                              ("郵送", "yóusòng"), ("転送", "zhuǎnsòng"), ("発送", "fāsòng")):
            line = "荷物を受け取り人に" + verb + "した翌日に電話をした。"
            result = convert(line)
            self.assertIn("rén に " + reading + " した yìrì", result.spoken)
            self.assertTrue(lint(result.ruby).passed, line)

    def test_contracted_auxiliary_on_the_second_search_verb(self) -> None:
        for form in ("受取人", "受け取り人", "受取り人"):
            for stem in ("探し", "さがし"):
                for tail in ("疲れちゃった。", "歩いちゃった。", "つかれちゃうよ。", "あるいちまった。", "あぐねちゃって。",
                             "疲れちまった。", "歩いちゃって。", "歩いてしまった。", "疲れてしまった。", "歩きたかった。",
                             "歩き回った。", "あるきまわった。", "疲れ果てた。", "つかれはてた。", "あるき回っていた。"):
                    line = form + stem + tail
                    speech = convert(form + "を" + stem + tail).spoken
                    self.assertEqual(convert(line).spoken, speech.replace(" rén を", " rén "), line)
                    self.assertEqual([s.text for s in to_tts_segments(line)][:2], ["うけとり", "人"])
                    self.assertTrue(lint(form + "[rén]" + stem + tail).passed, line)
                    self.assertFalse(lint(form + "[rěn]" + stem + tail).passed, line)

    def test_activity_suffixes_and_copulas_follow_a_complete_search_noun(self) -> None:
        for prefix in ("", "荷物を受け取り", "手紙を受取り"):
            for noun in ("人探し", "人さがし"):
                for tail in ("中だった。", "中です。", "中に", "中止です。", "済みだった。", "済みでした。",
                             "中じゃなかった。", "ずみだった。", "役だった。", "役じゃなかった。", "役になった。", "好きになった。", "中の話をした。"):
                    line = prefix + noun + tail
                    result = convert(line)
                    self.assertIn("ひとさがし", result.spoken, line)
                    self.assertFalse(lint(line.replace("人", "人[rén]")).passed, line)
                    self.assertTrue(lint(result.ruby).passed, line)
                line = prefix + noun + "中だった。"
                self.assertIn("ひとさがし zhōng だった。", convert(line).spoken)
                self.assertEqual([s.text for s in to_tts_segments(line)][-2:], ["中", "だった。"])
                self.assertFalse(lint(line.replace("中", "中[zhòng]")).passed)
                self.assertIn("中止[zhōngzhǐ]", convert(prefix + noun + "中止です。").ruby)
        self.assertEqual(convert("部屋の中だった。").spoken, "へやのなかだった。")
        self.assertFalse(lint("部屋の中[zhōng]だった。").passed)

    def test_delivery_noun_is_not_a_delivery_predicate(self) -> None:
        for stem in ("受け取り", "受取り"):
            left = "荷物を" + stem
            for obj in ("の送り迎えを手伝った。", "の送り先を調べた。", "に送り状を見せた。", "の送り主を探した。",
                        "に送り迎えを頼んだ。", "に渡し船の場所を聞いた。", "に届け出の方法を聞いた。",
                        "に送り仮名を聞いた。", "におくるみをもらった。", "に送り状番号を聞いた。"):
                line = left + "人" + obj
                other = left + "、人" + obj
                self.assertEqual(convert(line).spoken, convert(other).spoken.replace("、", ""), line)
                self.assertIn("うけとりひと", convert(line).spoken)
                self.assertFalse(lint(left + "人[rén]" + obj).passed)
            for tail in ("に渡し手紙を送った。", "に送ったので伝票を捨てた。", "の家に送り領収書をもらった。",
                         "にわたしたら伝票を見せた。", "に送ってから連絡をした。", "に送りました。"):
                self.assertIn("人[rén]", convert(left + "人" + tail).ruby, tail)
        self.assertEqual(convert("送り迎え").spoken, "おくりむかえ")
        self.assertEqual(convert("伝票").spoken, "chuánpiào")

    def test_native_method_suffix_and_formal_receipts(self) -> None:
        for word, reading in (("行き方", "いきかた"), ("乗り方", "のりかた"), ("送り方", "おくりかた"), ("渡し方", "わたしかた")):
            self.assertEqual(convert(word).spoken, reading)
            self.assertEqual(convert(word).ruby, word)
            self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(word)], [("ja", reading)])
        for word, output, reading in (("領収書", "领收书", "lǐngshōushū"), ("受領書", "受领书", "shòulǐngshū")):
            for surface in (word, output):
                line = surface + "をください。"
                self.assertEqual(convert(line).ruby, output + "[" + reading + "]をください。")
                self.assertEqual(convert(line).spoken, reading + " をください。")
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)], [("zh", output), ("ja", "をください。")])
                self.assertTrue(lint(convert(line).ruby).passed)
            self.assertEqual(convert(word + "類").tokens[-1].surface, "書類")
            self.assertEqual(convert(word + "いてね。").spoken, reading[:-3] + " かいてね。")

    def test_yukue_and_yuku_after_help(self) -> None:
        for prefix in ("", "荷物を受け取り"):
            line = prefix + "人助けにゆくえ不明者の情報を使う。"
            self.assertIn("ひとだすけ", convert(line).spoken)
            self.assertTrue(any("ひとだすけ" in s.text for s in to_tts_segments(line)))
            self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
        for tail in ("にゆく。", "にゆくつもり？", "にゆくまで", "にゆくよ。"):
            self.assertEqual(convert("受取人助け" + tail).spoken, "うけとり rén たすけ" + tail)

    def test_kana_after_recipient_and_unpunctuated_continuations(self) -> None:
        for stem in ("受け取り", "受取り", "受取"):
            for word in ("人あしらいの良い店員", "人さわがせな話", "人づかいの荒い店",
                         "人となりを知る", "人となりがわかる", "人となりこそ", "人でなしと呼ぶ"):
                with self.subTest(stem=stem, word=word):
                    text = "荷物を" + stem + word
                    self.assertNotIn("人[rén]", convert(text).ruby)
                    bad = lint("荷物を" + stem + "人[rén]" + word[1:])
                    self.assertIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in bad.issues})
            self.assertEqual(convert(stem + "人あしらい").spoken, "うけとりひとあしらい")
            self.assertEqual([s.bucket for s in to_tts_segments(stem + "人さわがせな")], ["ja"])
            for tail in ("となり配送を待った。", "となり、配送を待った。", "となりメールを待った。", "となり2日が過ぎた。",
                         "となります。", "となりたい。", "おしえてね。", "えらんでね。", "きめといてね。",
                         "かいてください。", "きまってない。", "まちがえないで。",
                         "きめてくださいね。", "おしえるね。", "えらんどくね。", "となりかけた。"):
                with self.subTest(stem=stem, tail=tail):
                    prefix = "私は" + stem + "人"
                    text = prefix + tail
                    self.assertIn("人[rén]", convert(text).ruby)
                    self.assertEqual(to_tts_segments(text)[1].text, "人")
                    annotated = convert(text).ruby
                    self.assertTrue(lint(annotated).passed, annotated)
                    self.assertFalse(lint(annotated.replace("[rén]", "[rěn]")).passed)

    def test_recipient_before_kana_predicates_and_distributive_particles(self) -> None:
        for stem in ("受取", "受取り", "受け取り"):
            for tail in ("きめてもいい？", "えらんでもいい？", "きめていい？", "おしえなさい。", "どうすればいい？",
                         "をきめてもいい？", "さがしてね。", "ちがいます。", "なだけです。", "なんですか？",
                         "さがしにくい。", "さがし直して。", "決め直した。", "まかせやすい。", "となりやすい。",
                         "まかせていい？", "まかせたよ。", "ごとに見る。", "ごとの様式です。", "ごとのようす。",
                         "ごとに分ける。", "ごとの名前です。", "あたりの数です。"):
                with self.subTest(stem=stem, tail=tail):
                    line = stem + "人" + tail
                    self.assertTrue(convert(line).spoken.startswith("うけとり rén "))
                    self.assertEqual([s.text for s in to_tts_segments(line)][:2], ["うけとり", "人"])
                    self.assertTrue(lint(stem + "人[rén]" + tail).passed)
            for tail, reading in (("なみの生活を送った。", "なみ"), ("ごとのように話した。", "ごと"),
                                  ("ごとだと思った。", "ごと"), ("ごとみたいに話した。", "ごと"), ("ごとではない。", "ごと"),
                                  ("あたりの良い店員", "あたり"), ("づかいが荒い", "づかい"),
                                  ("みしりの子", "みしり"), ("ちがいでした。", "ちがい")):
                with self.subTest(stem=stem, tail=tail):
                    line = "荷物を" + stem + "人" + tail
                    self.assertIn("うけとりひと" + reading, convert(line).spoken)
                    self.assertTrue(any("ひと" + reading in s.text and s.bucket == "ja" for s in to_tts_segments(line)))
                    bad = lint("荷物を" + stem + "人[rén]" + tail)
                    self.assertIn("WRONG_JUKUJIKUN_PINYIN", {i.code for i in bad.issues})

    def test_per_recipient_and_a_friendly_manner(self) -> None:
        for stem in ("受取", "受取り", "受け取り"):
            for form in ("あたり", "当たり", "当り"):
                with self.subTest(stem=stem, form=form):
                    line = stem + "人" + form + "の金額を確認してね。"
                    result = convert(line)
                    self.assertEqual(result.spoken, "うけとり rén あたりの jīné を quèrèn してね。")
                    self.assertEqual(result.ruby, stem + "人[rén]" + form + "の金额[jīné]を确认[quèrèn]してね。")
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)][:3],
                                     [("ja", "うけとり"), ("zh", "人"), ("ja", "あたりの")])
                    self.assertTrue(lint(result.ruby).passed)
                    self.assertFalse(lint(result.ruby.replace("[rén]", "[rěn]")).passed)
                    for tail in ("の良い人", "がいい人", "の悪さ", "がとてもよかった。"):
                        text = "荷物を" + stem + "人" + form + tail
                        self.assertIn("うけとりひとあたり", convert(text).spoken)
                        self.assertNotIn("人[rén]", convert(text).ruby)
                        self.assertFalse(lint(text.replace("人", "人[rén]", 1)).passed)

    def test_hito_adjectives_keep_their_reading_through_inflection(self) -> None:
        for stem in ("受取", "受取り", "受け取り"):
            for word, reading in (("人なつっこ", "ひとなつっこ"), ("人懐っこ", "ひとなつっこ"),
                                  ("人なつこ", "ひとなつこ"), ("人懐こ", "ひとなつこ"),
                                  ("人恋し", "ひとこいし"), ("人こいし", "ひとこいし")):
                for ending in ("い", "く", "かった。", "くない。", "ければ", "さ", "そうだ。", "すぎた。"):
                    with self.subTest(stem=stem, word=word, ending=ending):
                        line = stem + word + ending
                        self.assertEqual(convert(line).ruby, line)
                        self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)],
                                         [("ja", "うけとり" + reading + ending)])
                        self.assertFalse(lint(line.replace("人", "人[rén]")).passed)
        for sentence, phrase in (("荷物を受け取り人なつっこく笑った。", "うけとりひとなつっこく"),
                                 ("手紙を受け取り人恋しくなった。", "うけとりひとこいしく")):
            self.assertIn(phrase, convert(sentence).spoken)
            self.assertNotIn("人[rén]", convert(sentence).ruby)

    def test_clothes_with_particles_and_surname(self) -> None:
        for tail in ("っていいよね。", "すらない。", "ばかりです。", "しかない。", "くらい"):
            self.assertEqual(convert("服" + tail).spoken, "fú " + tail)
            self.assertEqual([s.bucket for s in to_tts_segments("服" + tail)], ["zh", "ja"])
        self.assertEqual(convert("服部です。").spoken, "はっとりです。")
        for compound, spoken in (("制服部門", "zhìfú bùmén"), ("洋服部分", "yángfú bùfen"),
                                 ("衣服", "yīfu"), ("服装", "fúzhuāng"), ("服部門", "fú bùmén")):
            self.assertEqual(convert(compound).spoken, spoken)
            self.assertEqual([s.bucket for s in to_tts_segments(compound)], ["zh"])
        self.assertEqual(convert("服部さんの服").ruby, "服部さんの服[fú]")
        self.assertEqual(convert("カジュアルな服ってどう？").spoken, "casual な fú ってどう？")
        self.assertEqual([s.bucket for s in to_tts_segments("着て帰ってね。")], ["ja"])

    def test_translation_compounds_keep_their_suffixes(self) -> None:
        for form in ("受取", "受取り", "受け取り"):
            with self.subTest(form=form):
                result = convert(form + "人数を確認してね。")
                self.assertEqual(result.ruby, form + "人数[rénshù]を确认[quèrèn]してね。")
                self.assertEqual(result.spoken, "うけとり rénshù を quèrèn してね。")
                self.assertEqual([s.text for s in to_tts_segments(form + "人数")], ["うけとり", "人数"])
        for day in "月火水木金土日":
            with self.subTest(day=day):
                word = day + "曜日中に"
                self.assertTrue(convert(word).spoken.endswith("び zhōng に"))
                self.assertTrue(convert(word).ruby.endswith("日中[zhōng]に"))
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(word)],
                                 [("zh", day + "曜"), ("ja", "び"), ("zh", "中"), ("ja", "に")])
                self.assertIn("中止", [t.surface for t in convert(day + "曜日中止").tokens])
        for word, natural, pinyin in [
            ("審査中", "审查中", "shěncházhōng"), ("審査後", "审查后", "shěncháhòu"),
            ("審査員", "审查员", "shěncháyuán"), ("審査会", "审查会", "shěncháhuì"),
            ("審査員長", "审查员长", "shěncháyuánzhǎng"),
        ]:
            for spelling in (word, natural):
                with self.subTest(spelling=spelling):
                    self.assertEqual(convert(spelling).ruby, f"{natural}[{pinyin}]")
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(spelling)], [("zh", natural)])
        for first in ("審査", "审查"):
            for second in ("中止", "後半", "会議"):
                with self.subTest(first=first, second=second):
                    self.assertEqual([p.surface for p in convert(first + second).tokens], [first, second])
        self.assertEqual(convert("審査の中").spoken, "shěnchá のなか")
        self.assertEqual(convert("審査の後").spoken, "shěnchá のあと")

    def test_counting_recipients_keeps_the_verb_in_japanese(self) -> None:
        for stem in ("受取", "受取り", "受け取り"):
            for term, simple, reading, tail in READING_CASES["number_terms"]:
                line = stem + "人" + term + tail
                with self.subTest(line=line):
                    result = convert(line)
                    self.assertTrue(result.spoken.startswith("うけとり rén " + reading))
                    self.assertIn(f"人[rén]{simple}[{reading}]", result.ruby)
                    self.assertEqual(to_tts_segments(line)[1].text, "人" + simple)
                    self.assertTrue(lint(result.ruby).passed)
                    self.assertFalse(lint(stem + "人数[rénshù]" + term[1:] + tail).passed)
            for ending in ("えてね。", "え直して。", "えた？", "えられる？", "えらんない。", "えないで。", "えよう。"):
                with self.subTest(stem=stem, ending=ending):
                    line = stem + "人数" + ending
                    result = convert(line)
                    self.assertEqual(result.spoken, "うけとり rén かぞ" + ending)
                    self.assertEqual(result.ruby, stem + "人[rén]数" + ending)
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)],
                                     [("ja", "うけとり"), ("zh", "人"), ("ja", "かぞ" + ending)])
                    self.assertTrue(lint(result.ruby).passed)
                    self.assertTrue(lint(convert(line, ConvertOptions(mixed="literal-on")).ruby).passed)
                    for wrong in ("人数[rénshù]", "人[rén]数[shù]", "人[rěn]数", "人数(rénshù)"):
                        self.assertFalse(lint(stem + wrong + ending).passed, wrong)
            for tail in ("を確認してね。", "えらんでね。", "が多い。", "って何人？"):
                line = stem + "人数" + tail
                self.assertTrue(convert(line).spoken.startswith("うけとり rénshù "))
                self.assertTrue(lint(stem + "人数[rénshù]" + tail).passed)
                self.assertFalse(lint(stem + "人[rén]数" + tail).passed)
            self.assertEqual(convert(stem + "人を数えてね。").spoken, "うけとり rén をかぞえてね。")
        self.assertEqual(convert("審査人数えてね。").spoken, "shěnchárén かぞえてね。")
        self.assertEqual(convert("審査員数えた？").spoken, "shěncháyuán かぞえた？")
        self.assertEqual(convert("審査数を確認してね。").spoken, "shěncháshù を quèrèn してね。")
        self.assertTrue(lint("受取人数[rénshù]を見て、受取人[rén]数えてね。").passed)
        self.assertFalse(lint("受取人数[rénshù]を見て、受取人数[rénshù]えてね。").passed)

    def test_review_chair_title_and_native_long_adjective(self) -> None:
        for noun in ("審査員", "审查员"):
            for ending in ("く務めてきた。", "い間やった。", "かった。", "ければ", "くない？", "くて", "かろう。", "すぎる。", "過ぎた。"):
                for particle in ("", "を"):
                    with self.subTest(noun=noun, ending=ending, particle=particle):
                        line = noun + particle + "長" + ending
                        result = convert(line)
                        self.assertTrue(result.spoken.startswith("shěncháyuán " + particle + "なが"))
                        self.assertTrue(result.ruby.startswith("审查员[shěncháyuán]" + particle + "長"))
                        self.assertEqual(to_tts_segments(line)[0].text, "审查员")
                        self.assertNotIn("審査員長", [i.span for i in lint(line).issues])
        line = "私は審査員長く務めてきた。"
        self.assertEqual(convert(line).spoken, "わたしは shěncháyuán ながく務めてきた。")
        self.assertIn('zh-CN">审查员</lang><lang xml:lang="ja-JP">ながく', to_ssml(line))
        self.assertTrue(lint("審査員[shěncháyuán]長く務めた。").passed)
        self.assertFalse(lint("審査員長[shěncháyuánzhǎng]く務めた。").passed)
        self.assertTrue(lint("審査員長[shěncháyuánzhǎng]いますか？").passed)
        for word in ("審査員長", "审查员长"):
            for tail in ("です。", "を務めた。", "から", "さん", "さえ", "すら", "くらい", "いますか？", "いる？",
                         "いらっしゃいますか？", "いないよ。", "いつ来る？", "いてくれて", "いまいる？", "いいですか？", "いらないよ。", "くん", "けれど", "ください。"):
                with self.subTest(word=word, tail=tail):
                    self.assertTrue(convert(word + tail).spoken.startswith("shěncháyuánzhǎng "))
                    self.assertEqual(to_tts_segments(word + tail)[0].text, "审查员长")
                    if word == "審査員長":
                        self.assertIn(word, [i.span for i in lint(word + tail).issues])

    def test_chair_title_before_an_honorific_or_reported_words(self) -> None:
        for tail in ("いらしたら、教えてください。", "いらしてますか？", "いらっしゃった？", "いわく、",
                     "そう言ってたよ。", "そう思う？", "そういう時は？", "そうおっしゃいました。", "いつもありがとう。",
                     "いちばん先に来た。", "そう言っていました。", "いそがしい？", "くわしいね。",
                     "いってらっしゃい。", "いかなかったの？", "いかがですか？", "いいじゃん。", "いるじゃん。"):
            with self.subTest(tail=tail):
                line = "審査員長" + tail
                result = convert(line)
                self.assertTrue(result.spoken.startswith("shěncháyuánzhǎng "))
                self.assertTrue(result.ruby.startswith("审查员长[shěncháyuánzhǎng]"))
                self.assertEqual(to_tts_segments(line)[0].text, "审查员长")
                self.assertIn("審査員長", [i.span for i in lint(line).issues])
                self.assertTrue(lint("審査員長[shěncháyuánzhǎng]" + tail).passed)
        self.assertEqual(convert("長いひも").spoken, "ながいひも")
        self.assertEqual(convert("もう審査員長いらしてますか？").spoken, "もう shěncháyuánzhǎng いらしてますか？")
        for tail in ("いですね。", "いらしい。", "そうです。", "いこと", "くつとめた。", "いね。", "いかな？", "いから。", "いって言った。", "いじゃん。", "いじゃない？"):
            self.assertTrue(convert("審査員長" + tail).spoken.startswith("shěncháyuán なが"))

    def test_length_of_service_before_kana_verbs(self) -> None:
        for tail in ("やらない。", "やりたい。", "やりたくない。", "やる。", "やれば", "やろう。", "やってきた。",
                     "つづけたい。", "つづけています。", "つづけてきた。", "つとめました。", "いよう。", "しよう。",
                       "がんばってきた。", "つとまらない。", "まかされている。", "ひきうけてきた。", "つとめあげた。", "ささえてきた。"):
            with self.subTest(tail=tail):
                line = "私も審査員長く" + tail
                self.assertEqual(convert(line).spoken, "わたしも shěncháyuán ながく" + tail)
                self.assertEqual(to_tts_segments(line)[-1].text, "ながく" + tail)
                self.assertTrue(lint("私も審査員[shěncháyuán]長く" + tail).passed)
                self.assertFalse(lint("私も審査員長[shěncháyuánzhǎng]く" + tail).passed)
        for tail in ("くやしいですか？", "くやまないで。", "くれぐれも", "くじを引いて。", "くるかな？", "くれた？", "くわしいね。", "くらいなら"):
            self.assertTrue(convert("審査員長" + tail).spoken.startswith("shěncháyuánzhǎng "))

    def test_document_and_fee_with_a_following_adverb_or_adjective(self) -> None:
        for noun, out, reading, tails in (
            ("審査費", "审查费", "shěncháfèi", ("やすいね。", "やすくなった？", "やすかったよ！", "やすそう。", "やすければ", "やすすぎる。")),
            ("報告書", "报告书", "bàogàoshū", ("きちんと読んでね。", "きょう出してね。", "きのう出した？", "きれいです。", "きっと届くよ。")),
        ):
            for tail in tails:
                line = noun + tail
                result = convert(line)
                self.assertTrue(result.spoken.startswith(reading + " "), line)
                self.assertTrue(result.ruby.startswith(out + "[" + reading + "]"), line)
                self.assertEqual(to_tts_segments(line)[0].text, out)
                self.assertTrue(lint(noun + "[" + reading + "]" + tail).passed, line)
                self.assertEqual([i.span for i in lint(line).issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"], [noun])
        for tail in ("きたい。", "き直して。", "きはじめた。", "きました。", "きにくい。", "きながら"):
            self.assertTrue(convert("報告書" + tail).spoken.startswith("bàogào かき"), tail)
        for tail in ("やす。", "やした。", "やそう。", "やしてね。"):
            self.assertEqual(convert("審査費" + tail).spoken, "shěnchá つい" + tail)

    def test_collection_and_cost_after_a_complete_noun(self) -> None:
        for noun, zh, suffix, py in (("報告書", "报告书", "集", "jí"), ("審査書", "审查书", "集", "jí"),
                                     ("制服", "制服", "代", "dài"), ("洋服", "洋服", "代", "dài"), ("衣服", "衣服", "代", "dài")):
            for form in (noun, zh):
                line = form + suffix + "を確認してね。"
                self.assertTrue(convert(line).spoken.split(" を")[0].endswith(py), line)
                self.assertEqual(to_tts_segments(line)[0].text, zh + suffix)
                self.assertTrue(lint(convert(line).ruby).passed, line)
        for line in ("集めてね。", "集うとき", "制服代わりに", "洋服代えて", "報告書集めてね。", "報告書集まった。"):
            self.assertNotIn("dài", convert(line).spoken, line)
            self.assertNotIn("jí", convert(line).spoken, line)
        self.assertEqual(convert("報告書集を読んだ。").spoken, "bàogàoshū jí を読んだ。")
        self.assertEqual(convert("制服代を払った。").spoken, "zhìfú dài を払った。")
        self.assertEqual(convert("洋服代払って。").spoken, "yángfú dài 払って。")
        self.assertEqual(convert("服代って何？").spoken, "fú dài ってなに？")
        self.assertEqual(convert("制服代金を").spoken, "zhìfú dàijīn を")
        self.assertEqual(convert("報告書集計して。").spoken, "bàogàoshū jíjì して。")

    def test_motion_with_focus_particles(self) -> None:
        for focus in ("も", "だけ", "は", "だけは", "だけでも", "さえ", "まで", "でも", "こそ", "すら"):
            for action in ("行った。", "いった。", "来てね。", "きたよ。", "行こう。"):
                for stem in ("受取", "受取り", "受け取り"):
                    for verb in ("助け", "探し"):
                        line = "困っている" + stem + "人" + verb + "に" + focus + action
                        other = line.replace("人", "人を")
                        self.assertEqual(convert(line).spoken, convert(other).spoken.replace(" rén を", " rén "), line)
                        self.assertTrue(lint(line.replace("人", "人[rén]")).passed, line)
                        self.assertEqual(to_tts_segments(line)[1].text, "人")
                self.assertIn("ひとだすけ", convert("趣味の人助けに" + focus + action).spoken)
            for tail in ("興味がある。", "参加した。", "詳しい。", "いくらかかる？"):
                line = "荷物を受け取り人助けに" + focus + tail
                self.assertIn("うけとりひとだすけ", convert(line).spoken, line)

    def test_costs_and_other_on_suffixes_after_a_known_compound(self) -> None:
        for form, written, pinyin in (
            ("審査料", "审查料", "shěncháliào"), ("審査費", "审查费", "shěncháfèi"),
            ("審査料金", "审查料金", "shěncháliàojīn"), ("審査費用", "审查费用", "shěncháfèiyòng"),
        ):
            for spelling in (form, written):
                with self.subTest(spelling=spelling):
                    phrase = spelling + "を確認してね。"
                    self.assertEqual(convert(phrase).ruby, f"{written}[{pinyin}]を确认[quèrèn]してね。")
                    self.assertEqual(convert(phrase).spoken, f"{pinyin} を quèrèn してね。")
                    spans = to_tts_segments(phrase)
                    self.assertEqual([(s.bucket, s.text) for s in spans],
                                     [("zh", written), ("ja", "を"), ("zh", "确认"), ("ja", "してね。")])
        for stem, ending, pinyin in [
            ("会議", "費", "fèi"), ("会議", "室", "shì"), ("登録", "料", "liào"),
            ("審査", "用", "yòng"), ("審査", "制", "zhì"), ("審査員", "数", "shù"),
            ("受取人", "用", "yòng"), ("受取人", "別", "bié"), ("土曜日", "分", "fēn"),
            ("審査", "時", "shí"), ("審査", "者", "zhě"), ("審査", "官", "guān"),
            ("審査", "票", "piào"), ("審査期間", "中", "zhōng"),
        ]:
            with self.subTest(stem=stem, ending=ending):
                self.assertTrue(convert(stem + ending).spoken.endswith(pinyin))
        self.assertEqual(convert("時間費やした").spoken, "shíjiān 費やした")
        self.assertTrue(convert("意味分からない").spoken.endswith("分からない"))
        self.assertEqual(convert("審査時間").spoken, "shěnchá shíjiān")
        self.assertEqual(convert("審査時点").spoken, "shěnchá shídiǎn")
        self.assertEqual(convert("その時").spoken, "そのとき")
        self.assertEqual(convert("審査前に").spoken, "shěnchá まえに")
        self.assertNotIn("rì", convert("審査日に").spoken)
        self.assertNotIn("dài", convert("審査待ち").spoken)
        self.assertEqual(convert("費やす").spoken, "費やす")
        self.assertEqual(convert("審査員の数").spoken, "shěncháyuán の数")

    def test_ambiguous_kanji_require_a_whole_compound(self) -> None:
        for draft, standalone in [
            ("彼は突然額に手を当てた。", "額"), ("一応数を確認してね。", "数"),
            ("実際額に手を当てた。", "額"), ("実際数を確認した。", "数"),
            ("職場の数を確認した。", "数"),
        ]:
            with self.subTest(draft=draft):
                result = convert(draft)
                self.assertNotIn(standalone + "[", result.ruby)
                self.assertEqual(next(t for t in result.tokens if t.surface == standalone).stratum.language_bucket, "ja")
                self.assertFalse(any(standalone in s.text for s in to_tts_segments(draft) if s.bucket == "zh"))
        for word, pinyin in (("審査員数", "shěncháyuánshù"), ("審査額", "shěnchá'é"), ("審査数", "shěncháshù")):
            with self.subTest(word=word):
                self.assertEqual(convert(word).spoken, pinyin)
                self.assertEqual([s.bucket for s in to_tts_segments(word)], ["zh"])

    def test_review_nouns_end_before_the_next_word(self) -> None:
        for word, expected, pinyin in [
            ("審査書", "审查书", "shěncháshū"), ("審査表", "审查表", "shěnchábiǎo"),
            ("審査外", "审查外", "shěncháwài"), ("審査内", "审查内", "shěnchánèi"),
            ("審査上", "审查上", "shěncháshàng"), ("審査人", "审查人", "shěnchárén"),
        ]:
            for spelling in (word, expected):
                with self.subTest(spelling=spelling):
                    self.assertEqual(convert(spelling).ruby, f"{expected}[{pinyin}]")
                    self.assertEqual(convert(spelling + "です。").spoken, f"{pinyin} です。")
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(spelling + "を")],
                                     [("zh", expected), ("ja", "を")])
        for second in ("書類", "表示", "外部", "内容", "上限", "人数"):
            with self.subTest(second=second):
                self.assertEqual([t.surface for t in convert("審査" + second).tokens], ["審査", second])
        for term in ("料金表", "費用表", "結果表", "基準表", "基準書", "結果通知書", "報告書"):
            with self.subTest(term=term):
                self.assertEqual([s.bucket for s in to_tts_segments("審査" + term)], ["zh"])
        self.assertEqual(convert("審査料金表示").spoken, "shěncháliàojīn biǎoshì")
        self.assertEqual(convert("報告書いてね").spoken, "bàogào かいてね")
        self.assertEqual(convert("報告書ください").spoken, "bàogàoshū ください")
        self.assertEqual(convert("審査の外").spoken, "shěnchá のそと")
        for verb, reading in [("書いてね", "かいてね"), ("書いた", "かいた"), ("外れた", "はずれた"),
                              ("外して", "はずして"), ("上がった", "あがった"), ("表す", "あらわす")]:
            with self.subTest(verb=verb):
                self.assertEqual(convert("審査" + verb).spoken, "shěnchá " + reading)
                warned = [i.span for i in lint("審査" + verb).issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"]
                self.assertEqual(warned, ["審査"])
        self.assertEqual(convert("審査書ください").spoken, "shěncháshū ください")
        self.assertEqual(convert("審査外って").spoken, "shěncháwài って")

    def test_review_order_and_seal_keep_the_last_reading(self) -> None:
        for term, output, reading in (
            ("審査順", "审查顺", "shěncháshùn"), ("審査印", "审查印", "shěncháyìn"),
            ("審査歴", "审查历", "shěnchálì"), ("審査局", "审查局", "shěnchájú"),
            ("審査団", "审查团", "shěnchátuán"), ("審査証", "审查证", "shěncházhèng"),
            ("審査代", "审查代", "shěnchádài"), ("審査期", "审查期", "shěncháqī"),
        ):
            for spelling in (term, output):
                with self.subTest(spelling=spelling):
                    phrase = spelling + "に"
                    self.assertEqual(convert(phrase).ruby, f"{output}[{reading}]に")
                    self.assertEqual(convert(phrase).spoken, reading + " に")
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(phrase)], [("zh", output), ("ja", "に")])
            warnings = [i.span for i in lint(term + "です。").issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"]
            self.assertEqual(warnings, [term])
        for word in ("順位", "順序", "順番", "印刷", "印象", "印鑑", "歴史", "団体", "証明", "代行", "期間"):
            with self.subTest(word=word):
                self.assertEqual([t.surface for t in convert("審査" + word).tokens], ["審査", word])
                self.assertEqual([s.bucket for s in to_tts_segments("審査" + word)], ["zh"])
                self.assertNotIn("審査" + word[0], [i.span for i in lint("審査" + word).issues])
        self.assertTrue(convert("審査順に並べてください。").spoken.startswith("shěncháshùn に"))
        self.assertTrue(convert("審査印を押してください。").spoken.startswith("shěncháyìn を"))
        for term, reading, tails in (
            ("審査順", "shěncháshùn", ("教えて。", "決めてね。", "変えたい。")),
            ("審査印", "shěncháyìn", ("押しといてね。", "下さい。", "付けてね。")),
        ):
            for tail in tails:
                with self.subTest(term=term, tail=tail):
                    self.assertTrue(convert(term + tail).spoken.startswith(reading + " "))
                    self.assertIn(term, [i.span for i in lint(term + tail).issues])
        self.assertEqual([s.bucket for s in to_tts_segments("印をつける。")], ["ja"])

    def test_review_nouns_before_actions_and_native_stems(self) -> None:
        for noun, output, reading, tail in (
            ("審査代", "审查代", "shěnchádài", "払ってね。"),
            ("審査代", "审查代", "shěnchádài", "を払ってね。"),
            ("審査代", "审查代", "shěnchádài", "わかる？"),
            ("審査証", "审查证", "shěncházhèng", "見せてね。"),
            ("審査証", "审查证", "shěncházhèng", "書いてね。"),
            ("審査印", "审查印", "shěncháyìn", "確認しといて。"),
            ("審査順", "审查顺", "shěncháshùn", "変更して。"),
            ("審査歴", "审查历", "shěnchálì", "教えて。"),
            ("審査局", "审查局", "shěnchájú", "探して。"),
            ("審査団", "审查团", "shěnchátuán", "来たよ。"),
            ("審査期", "审查期", "shěncháqī", "決めてね。"),
            ("報告書", "报告书", "bàogàoshū", "送信しました。"),
            ("結果表", "结果表", "jiéguǒbiǎo", "受け取った？"),
        ):
            for form in (noun, output):
                with self.subTest(form=form, tail=tail):
                    result = convert(form + tail)
                    self.assertEqual(result.tokens[0].surface, form)
                    self.assertTrue(result.spoken.startswith(reading + " "))
                    self.assertTrue(result.ruby.startswith(f"{output}[{reading}]"))
                    self.assertTrue(to_tts_segments(form + tail)[0].text.startswith(output))
            self.assertIn(noun, [i.span for i in lint(noun + tail).issues])
        for noun, output, reading, stem, kana, endings in (
            ("審査", "审查", "shěnchá", "代", "か", ("わってくれない？", "われる？", "わりに", "わらない", "わろう", "えた")),
            ("結果", "结果", "jiéguǒ", "表", "あらわ", ("れてきた。", "れる？", "れなかった", "れそう")),
        ):
            for ending in endings:
                for form in (noun, output):
                    with self.subTest(form=form, stem=stem, ending=ending):
                        line = form + stem + ending
                        self.assertEqual(convert(line).ruby, f"{output}[{reading}]{stem}{ending}")
                        self.assertEqual(convert(line).spoken, f"{reading} {kana}{ending}")
                        self.assertIn(f'zh-CN">{output}</lang><lang xml:lang="ja-JP">{kana}{ending}</lang>', to_ssml(line))
                self.assertEqual([i.span for i in lint(noun + stem + ending).issues
                                  if i.code == "SHINJITAI_UNANNOTATED_KANGO"], [noun])
        self.assertEqual(convert("審査証書いてね。").spoken, "shěncházhèng かいてね。")
        self.assertEqual([s.text for s in to_tts_segments("審査証書を見せて。")], ["审查证书", "を見せて。"])
        self.assertEqual(convert("今日の審査代わってくれない？").spoken, "きょうの shěnchá かわってくれない？")
        self.assertEqual(convert("テストの結果表れてきた。").spoken, "test の jiéguǒ あらわれてきた。")
        self.assertEqual(convert("審査代わりにチェックした。").spoken, "shěnchá かわりに check した。")

    def test_compound_nouns_keep_their_particles(self) -> None:
        for word, simplified, pinyin in (
            ("審査書", "审查书", "shěncháshū"), ("報告書", "报告书", "bàogàoshū"),
            ("審査表", "审查表", "shěnchábiǎo"), ("審査外", "审查外", "shěncháwài"),
        ):
            for tail in ("しかありません", "すらない", "かな？", "くらい", "けど", "さえ"):
                with self.subTest(word=word, tail=tail):
                    text = word + tail
                    self.assertEqual(convert(text).ruby, f"{simplified}[{pinyin}]{tail}")
                    self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(text)],
                                     [("zh", simplified), ("ja", tail)])
                    self.assertEqual([i.span for i in lint(text).issues
                                      if i.code == "SHINJITAI_UNANNOTATED_KANGO"], [word])
        for verb, reading in (("書きます", "かきます"), ("書かない", "かかない"), ("書く", "かく"),
                              ("書けば", "かけば"), ("外さない", "はずさない"), ("表した", "あらわした")):
            self.assertEqual(convert("審査" + verb).spoken, "shěnchá " + reading)

    def test_report_before_inflected_write_is_not_a_document(self) -> None:
        for ending in ("き終わった？", "きに行く。", "き終えたよ。", "けそう？", "いといてね！", "いちゃった", "くだけ",
                       "きなさい", "き直して", "ければ", "かなくて", "こうよ", "くつもり",
                        "かねばならない。", "かされる", "かざるを得ない", "こ！", "こっか？", "こか？"):
            with self.subTest(ending=ending):
                text = "報告書" + ending
                self.assertEqual(convert(text).ruby, "报告[bàogào]書" + ending)
                self.assertTrue(convert(text).spoken.startswith("bàogào か"))
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(text)][:1], [("zh", "报告")])
                self.assertEqual([i.span for i in lint(text).issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"],
                                 ["報告"])
        self.assertEqual(convert("先に報告書いといてね。").spoken, "先に bàogào かいといてね。")

    def test_requests_for_a_report_are_distinct_from_writing_one(self) -> None:
        for tail in ("くんない？", "くんねえ？", "くんないかな？", "こそ", "見せてね。", "送ってください。", "くれない？", "ください。",
                     "いただけますか？", "いただきました。", "下さい。", "頂けますか？", "貰える？", "欲しい",
                      "いただけない？", "いただけず困っています。", "いただけませんか？", "いただけなかった。",
                      "いただければ", "いただけぬ", "いただけなくて", "いただけそうです。"):
            with self.subTest(tail=tail):
                line = "報告書" + tail
                self.assertEqual(convert(line).ruby, "报告书[bàogàoshū]" + tail)
                self.assertEqual([(s.bucket, s.text) for s in to_tts_segments(line)],
                                 [("zh", "报告书"), ("ja", tail)])
                self.assertEqual([i.span for i in lint(line).issues if i.code == "SHINJITAI_UNANNOTATED_KANGO"],
                                 ["報告書"])
        for tail in ("くんだよ。", "くんですか？", "くんなら", "いただけだよ。", "いてください。",
                      "いただけなのに、怒られた。", "いただけなんだ。", "いただけなんです。", "いただけなら"):
            self.assertEqual(convert("報告書" + tail).spoken, "bàogào か" + tail)

    def test_numeric_hours_preserve_native_time_and_durations(self) -> None:
        self.assertEqual(convert("午後3時").natural, "午后 3时")
        self.assertEqual(convert("3時").tokens[0].confidence, "heuristic")
        self.assertEqual(convert("午後3時").spoken, "wǔhòu sānshí")
        for surface, spoken in [
            ("午前０９時半", "wǔqián jiǔshíbàn"), ("00時", "língshí"),
            ("10時", "shíshí"), ("12時", "shíèrshí"), ("20時", "èrshíshí"),
            ("２４時", "èrshísìshí"), ("3时", "sānshí"),
            ("その時", "そのとき"), ("3時間", "3 shíjiān"), ("3時計", "3 とけい"),
        ]:
            with self.subTest(surface=surface):
                self.assertEqual(convert(surface).spoken, spoken)
        for surface in ("25時", "123時", "１２３時", "A3時", "A３時", "Ａ３時", "Ａ＿３時", "A-3時"):
            with self.subTest(surface=surface):
                self.assertFalse(any(t.pinyin for t in convert(surface).tokens))
        lex = Lexicon.load()
        del lex.kanji_chars["時"]
        self.assertEqual(convert("3時", lexicon=lex).spoken, "3 とき")
        opts = ConvertOptions(script="shinjitai", pinyin="inline")
        result = convert("午後3時です。", opts)
        self.assertEqual(result.ruby, "午後[wǔhòu]3時[sānshí]です。")
        self.assertTrue(lint(result.ruby).passed)
        self.assertTrue(lint(result.natural).passed)
        self.assertTrue(lint("3時間[shíjiān]です。3時[sānshí]です。").passed)
        for example in (
            "その時[shí]です。", "3時[sìshí]です。", "123時[sānshí]です。",
            "3時[sānshí]間です。", "3時(sānshí)計です。", "A-3時[sānshí]です。",
            "Ａ３時[sānshí]です。", "Ａ＿３時[sānshí]です。",
        ):
            self.assertFalse(lint(example).passed)
        self.assertEqual(
            [(s.bucket, s.text) for s in to_tts_segments("午後3時です。", opts)],
            [("zh", "午后3时"), ("ja", "です。")],
        )

    def test_literal_on_mixed_readings(self) -> None:
        opts = ConvertOptions(mixed="literal-on")
        word = convert("職場", opts)
        self.assertEqual((word.natural, word.ruby, word.spoken), ("职场", "职[zhí]场[chǎng]", "zhí chǎng"))
        self.assertEqual(convert("職場").spoken, "zhí ば")
        self.assertEqual(convert("職場", ConvertOptions(mixed="keep-ja")).spoken, "しょくば")
        original_script = ConvertOptions(mixed="literal-on", script="shinjitai")
        self.assertEqual(convert("職場", original_script).natural, "職場")
        self.assertEqual(to_tts_segments("職場", original_script)[0].text, "职场")

        for surface, entry in Lexicon.load().mixed_readings.items():
            with self.subTest(surface=surface):
                result = convert(surface, opts)
                parts = result.tokens[0].subtokens
                self.assertEqual("".join(part.surface for part in parts), surface)
                self.assertEqual("".join(part.reading_ja for part in parts), entry["reading"])
                if any(p["type"] == "kun" for p in entry["parts"]):
                    self.assertNotEqual(result.spoken, convert(surface).spoken)
                else:
                    self.assertEqual(result.spoken, convert(surface).spoken)
                for part in parts:
                    if all("ぁ" <= c <= "ゖ" for c in part.surface):
                        self.assertEqual(part.stratum.language_bucket, "ja")
                    else:
                        self.assertEqual(part.stratum.language_bucket, "zh")
                        self.assertTrue(part.pinyin)
                        self.assertTrue(part.zh_simp)

    def test_literal_on_preserves_japanese_voice_for_kana(self) -> None:
        opts = ConvertOptions(mixed="literal-on")
        for surface, first in [("朝ご飯", "朝"), ("晩ご飯", "晚")]:
            segments = to_tts_segments(surface, opts)
            self.assertEqual(
                [(s.bucket, s.text) for s in segments],
                [("zh", first), ("ja", "ご"), ("zh", "饭")],
            )
        # Existing user lexicons need no migration.
        lex = Lexicon.load()
        part = lex.mixed_readings["職場"]["parts"][1]
        del part["pinyin"], part["zh_simp"]
        self.assertEqual(convert("職場", opts, lex).spoken, "zhí ば")
        self.assertEqual(to_tts_segments("職場", opts, lex)[1].bucket, "ja")

    def test_invalid_option_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            convert("確認", options=ConvertOptions(format="xml"))
        with self.assertRaises(ValueError):
            convert("確認", options=ConvertOptions(false_friends="unknown"))


if __name__ == "__main__":
    unittest.main()
