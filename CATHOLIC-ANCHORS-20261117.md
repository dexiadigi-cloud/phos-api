# Catholic devotional verse anchors — Nov 17, 2026

Jeremiah decided Nov 16, 2026: assign verse anchors (not correcting the signup message).
The gap: all 134 devotional rows in `practice_presence` (Brother Lawrence, 20 rows) and
`imitation_christ` (Thomas a Kempis, 114 rows) had an empty `anchor_ref`, so the anchor-based
devotional query could never return them for any pastor, Catholic included — while the signup
Catholic message promises they join the classic devotional rotation.

## Result

- **Anchored: 109 of 134** (Imitation 103, Practice 6)
- **Flagged, anchor left empty: 25** (listed below with reasons)
- Every anchor is a single verse in the table's existing format (full book name, e.g. "John 8:12"),
  grounded in the row's own body text — an explicit quotation/citation in the text first, otherwise
  the verse whose teaching the entry clearly expounds. Nothing was invented: rows with no clear
  verse were flagged, not guessed.
- Every anchor was validated with the API's own `parse_reference` against KJV bounds before writing
  (the same parser the verse-study endpoint uses; unparseable anchors are silently skipped there).
- One assignment was rejected at validation: id 1874 (Bk 1, Ch 24) quotes Wisdom 5:1, but Wisdom is
  deuterocanonical — `parse_reference` rejects it and no existing anchor uses a deuterocanonical
  book. It is flagged, not anchored.
- Backup: `data/study.db.bak-20261117-catholic-anchors`. Only `anchor_ref` on these 134 rows changed.
- Tests updated (4 assertions that expected empty anchors now expect an anchor except on the
  flagged days): `api/tests/batch3_frag_imitation.py`, `api/tests/batch3_frag_practice.py`,
  `api/tests/test_batch3.py` (2 sites). Suite: **362 passed, 0 failed**.
- Live-server check (port 8123, stopped after): `/health` ok; Imitation day 1 anchor John 8:12;
  Practice day 3 anchor John 15:5; `GET /v1/verse-study/John/8/12` returns imitation_christ as
  an exact match, first in the list. The Catholic devotionals now participate in anchor matching.
- Note: the anchors reach Flockpath only with the next bundle build (separate step; the shipped
  66-source bundle still carries the empty anchors). No bundle swap was done here.

## Anchored rows

| id | source | day | title | anchor | evidence |
|---|---|---|---|---|---|
| 1833 | practice_presence | 3 | Second Conversation | John 15:5 | LORD, I cannot do this unless Thou enablest me; as he could do nothing of himself, GOD would not fail to give him strength. |
| 1835 | practice_presence | 5 | Fourth Conversation | Mark 9:23 | That all things are possible to him who believeth, that they are less difficult to him who hopeth. |
| 1836 | practice_presence | 6 | First Letter | Psalm 16:8 | When we are faithful to keep ourselves in His holy Presence, and set Him always before us. |
| 1844 | practice_presence | 14 | Ninth Letter | Matthew 6:21 | When we come to love Him, we shall then also think of Him often, for our heart will be with our treasure. |
| 1849 | practice_presence | 19 | Fourteenth Letter | Matthew 7:7 | Knock, persevere in knocking, and I answer for it that He will open to you in His due time. |
| 1850 | practice_presence | 20 | Fifteenth Letter | Job 2:10 | We should always be ready to receive equally and with indifference from His Hand the sweet and the bitter. |
| 1851 | imitation_christ | 1 | Book 1, Chapter 1: Of the imitation of Christ, and of contempt of the world and all its vanities | John 8:12 | He that followeth me shall not walk in darkness, saith the Lord; footnote (1) John viii. 12. |
| 1852 | imitation_christ | 2 | Book 1, Chapter 2: Of thinking humbly of oneself | Romans 12:3 | Be not high-minded, but rather confess thine ignorance. Why desirest thou to lift thyself above another? |
| 1853 | imitation_christ | 3 | Book 1, Chapter 3: Of the knowledge of truth | Psalm 94:12 | Happy is the man whom Truth by itself doth teach; footnote (1) Psalm xciv. 12. |
| 1854 | imitation_christ | 4 | Book 1, Chapter 4: Of prudence in action | 1 John 4:1 | We must not trust every word of others or feeling within ourselves, but cautiously and patiently try the matter, whether it be of God. |
| 1855 | imitation_christ | 5 | Book 1, Chapter 5: Of the reading of Holy Scriptures | Psalm 117:2 | Men pass away, but the truth of the Lord endureth for ever. |
| 1856 | imitation_christ | 6 | Book 1, Chapter 6: Of inordinate affections | Psalm 37:11 | The poor and lowly of heart abide in the multitude of peace. |
| 1857 | imitation_christ | 7 | Book 1, Chapter 7: Of fleeing from vain hope and pride | James 4:6 | Trust in the favour of God, who resisteth the proud and giveth grace to the humble. |
| 1859 | imitation_christ | 9 | Book 1, Chapter 9: Of Obedience and Subjection | Hebrews 13:17 | It is verily a great thing to live in obedience, to be under authority, and not to be at our own disposal. |
| 1860 | imitation_christ | 10 | Book 1, Chapter 10: Of the danger of superfluity of words | Proverbs 10:19 | Many a time I wish that I had held my peace, and had not gone amongst men; we so rarely resume our silence without some hurt. |
| 1862 | imitation_christ | 12 | Book 1, Chapter 12: Of the uses of adversity | Psalm 119:71 | It is good for us that we sometimes have sorrows and adversities, for they often make a man lay to heart that he is only a stranger. |
| 1863 | imitation_christ | 13 | Book 1, Chapter 13: Of resisting temptation | 1 Corinthians 10:13 | As St. Paul saith, with the temptation make a way to escape that we may be able to bear it; footnote (2) 1 Corinthians x. 13. |
| 1864 | imitation_christ | 14 | Book 1, Chapter 14: On avoiding rash judgment | Matthew 7:1 | Look well unto thyself, and beware that thou judge not the doings of others. In judging others a man laboureth in vain. |
| 1865 | imitation_christ | 15 | Book 1, Chapter 15: Of works of charity | 1 Corinthians 13:3 | Without charity no work profiteth, but whatsoever is done in charity, however small... bringeth forth good fruit |
| 1866 | imitation_christ | 16 | Book 1, Chapter 16: Of bearing with the faults of others | Galatians 6:2 | But now hath God thus ordained, that we may learn to bear one another's burdens |
| 1867 | imitation_christ | 17 | Book 1, Chapter 17: Of a Religious life | 1 Corinthians 4:10 | Thou wilt have to be counted as a fool for Christ, if thou wilt lead a religious life |
| 1868 | imitation_christ | 18 | Book 1, Chapter 18: Of the example of the holy fathers | John 12:25 | they hated their souls in this world that they might keep them unto life eternal |
| 1869 | imitation_christ | 19 | Book 1, Chapter 19: Of the exercises of a religious man | Luke 12:43 | Blessed is that servant, as the Evangelist Luke hath it, whom, when the Lord cometh He shall find watching |
| 1870 | imitation_christ | 20 | Book 1, Chapter 20: Of the love of solitude and silence | Psalm 4:4 | Commune with your own heart in your own chamber and be still |
| 1871 | imitation_christ | 21 | Book 1, Chapter 21: Of compunction of heart | Psalm 80:5 | Feed me, O Lord, with bread of tears, and give me plenteousness of tears to drink |
| 1872 | imitation_christ | 22 | Book 1, Chapter 22: On the contemplation of human misery | Psalm 25:17 | the prophet devoutly prayeth to be freed from them, saying, Deliver me from my necessities, O Lord |
| 1873 | imitation_christ | 23 | Book 1, Chapter 23: Of meditation upon death | Matthew 24:44 | For at such an hour as ye think not, the Son of Man cometh |
| 1875 | imitation_christ | 25 | Book 1, Chapter 25: Of the zealous amendment of our whole life | Psalm 37:3 | Hope in the Lord and be doing good, saith the Prophet; dwell in the land and thou shalt be fed with its riches |
| 1876 | imitation_christ | 26 | Book 2, Chapter 1: Of the inward life | Luke 17:21 | The kingdom of God is within you, saith the Lord |
| 1877 | imitation_christ | 27 | Book 2, Chapter 2: Of lowly submission | James 4:6 | to the humble He bestoweth great grace, and when he is cast down He raiseth him to glory |
| 1878 | imitation_christ | 28 | Book 2, Chapter 3: Of the good, peaceable man | Matthew 5:9 | First keep thyself in peace, and then shalt thou be able to be a peacemaker towards others |
| 1879 | imitation_christ | 29 | Book 2, Chapter 4: Of a pure mind and simple intention | Matthew 5:8 | A pure heart seeth the very depths of heaven and hell |
| 1880 | imitation_christ | 30 | Book 2, Chapter 5: Of self-esteem | Matthew 7:3 | We blame little faults in others and pass over great faults in ourselves |
| 1881 | imitation_christ | 31 | Book 2, Chapter 6: Of the joy of a good conscience | 2 Corinthians 1:12 | The testimony of a good conscience is the glory of a good man |
| 1882 | imitation_christ | 32 | Book 2, Chapter 7: Of loving Jesus above all things | Matthew 10:37 | He must give up all that he loveth for his Beloved, for Jesus will be loved alone above all things |
| 1883 | imitation_christ | 33 | Book 2, Chapter 8: Of the intimate love of Jesus | Psalm 73:25 | How senseless and vain if thou desirest aught beyond Jesus! Is not this greater loss than if thou shouldst lose the whole world? |
| 1884 | imitation_christ | 34 | Book 2, Chapter 9: Of the lack of all comfort | Psalm 30:6 | Wherefore one said when the favour of God was present with him, I said in my prosperity I shall never be moved |
| 1885 | imitation_christ | 35 | Book 2, Chapter 10: Of gratitude for the Grace of God | Matthew 22:21 | Give unto God the thing which is God's... give thanks unto God for His grace, but for thyself alone confess thy fault |
| 1886 | imitation_christ | 36 | Book 2, Chapter 11: Of the fewness of those who love the Cross of Jesus | Luke 17:10 | When ye have done all things that are commanded you, say, we are unprofitable servants |
| 1887 | imitation_christ | 37 | Book 2, Chapter 12: Of the royal way of the Holy Cross | Matthew 16:24 | If any man will come after Me, let him deny himself and take up his Cross and follow Me |
| 1888 | imitation_christ | 38 | Book 3, Chapter 1: Of the inward voice of Christ to the faithful soul | Psalm 85:8 | I will hearken what the Lord God shall say within me |
| 1889 | imitation_christ | 39 | Book 3, Chapter 2: What the truth saith inwardly without noise of words | 1 Samuel 3:9 | Speak Lord, for thy servant heareth |
| 1890 | imitation_christ | 40 | Book 3, Chapter 3: How all the words of God are to be heard with humility, and how many consider them not | John 6:63 | My words are spirit, and they are life |
| 1891 | imitation_christ | 41 | Book 3, Chapter 4: How we must walk in truth and humility before God | John 8:32 | If the truth shall make thee free, thou shalt be free indeed |
| 1892 | imitation_christ | 42 | Book 3, Chapter 5: Of the wonderful power of the Divine Love | 1 Corinthians 13:4 | Love is swift, sincere, pious, pleasant, gentle, strong, patient, faithful, prudent, long-suffering, manly, and never seeking her own |
| 1893 | imitation_christ | 43 | Book 3, Chapter 6: Of the proving of the true lover | Psalm 27:1 | The Lord is my light and my salvation: whom then shall I fear? |
| 1894 | imitation_christ | 44 | Book 3, Chapter 7: Of hiding our grace under the guard of humility | Jeremiah 10:23 | For the way of a man is not in himself, but it is God's to give and to console, when He will |
| 1895 | imitation_christ | 45 | Book 3, Chapter 8: Of a low estimation of self in the sight of God | Genesis 18:27 | I will speak unto my Lord who am but dust and ashes |
| 1896 | imitation_christ | 46 | Book 3, Chapter 9: That all things are to be referred to God, as the final end | Luke 18:19 | there is none good but one, that is God, Who is to be praised above all things |
| 1897 | imitation_christ | 47 | Book 3, Chapter 10: That it is sweet to despise the world and to serve God | Psalm 31:19 | Oh how plentiful is Thy goodness which Thou hast laid up for them that fear Thee! |
| 1899 | imitation_christ | 49 | Book 3, Chapter 12: Of the inward growth of patience, and of the struggle against evil desires | Psalm 37:4 | Delight thou in the Lord, and He shall give thee thy heart's desire. |
| 1900 | imitation_christ | 50 | Book 3, Chapter 13: Of the obedience of one in lowly subjection after the example of Jesus Christ | Philippians 2:8 | I became the most humble and despised of men, that by My humility thou mightest overcome thy pride. Learn to obey, O dust! |
| 1901 | imitation_christ | 51 | Book 3, Chapter 14: Of meditation upon the hidden judgments of God, that we may not be lifted up because of our well-doing | Isaiah 29:16 | For how shall the clay boast against Him that fashioned it? |
| 1902 | imitation_christ | 52 | Book 3, Chapter 15: How we must stand and speak, in everything that we desire | Luke 22:42 | Let Thy will be mine, and let my will alway follow Thine, and entirely accord with it. |
| 1903 | imitation_christ | 53 | Book 3, Chapter 16: That true solace is to be sought in God alone | Philippians 3:20 | the spiritual and pure in heart sometimes taste, whose conversation is in heaven. |
| 1904 | imitation_christ | 54 | Book 3, Chapter 17: That all care is to be cast upon God | 1 Peter 5:7 | too insecurely doth he stand who casteth not all his care upon Thee. |
| 1905 | imitation_christ | 55 | Book 3, Chapter 18: That temporal miseries are to be borne patiently after the example of Christ | 1 Peter 2:21 | that thou mightest learn patience and mightest bear temporal miseries without murmuring. |
| 1906 | imitation_christ | 56 | Book 3, Chapter 19: Of bearing injuries, and who shall be approved as truly patient | Hebrews 12:4 | consider My suffering and that of My saints. Thou hast not yet resisted unto blood. |
| 1907 | imitation_christ | 57 | Book 3, Chapter 20: Of confession of our infirmity and of the miseries of this life | Psalm 32:5 | I will acknowledge my sin unto Thee; I will confess to Thee, Lord, my infirmity. |
| 1908 | imitation_christ | 58 | Book 3, Chapter 21: That we must rest in God above all goods and gifts | Psalm 73:25 | nothing else pleaseth or shall please, save Thou, my God, my hope, my eternal salvation. |
| 1909 | imitation_christ | 59 | Book 3, Chapter 22: Of the recollection of God’s manifold benefits | Psalm 103:2 | to be mindful of Thy benefits, both general and special, with great reverence and diligent meditation |
| 1910 | imitation_christ | 60 | Book 3, Chapter 23: Of four things which bring great peace | Matthew 11:29 | Seek always after the lowest place, and to be subject to all. Wish always and pray that the will of God be fulfilled in thee. |
| 1911 | imitation_christ | 61 | Book 3, Chapter 24: Of avoiding of curious inquiry into the life of another | John 21:22 | What is that to thee? Follow thou Me. |
| 1912 | imitation_christ | 62 | Book 3, Chapter 25: Wherein firm peace of heart and true profit consist | John 14:27 | Peace I leave with you, My peace I give unto you, not as the world giveth give I unto you. |
| 1914 | imitation_christ | 64 | Book 3, Chapter 27: That personal love greatly hindereth from the highest good | Luke 14:33 | Renounce all things, and thou shalt find all things; give up thy lust, and thou shalt find rest. |
| 1915 | imitation_christ | 65 | Book 3, Chapter 28: Against the tongues of detractors | Galatians 1:10 | he who seeketh not to please men, nor feareth to displease, shall enjoy abundant peace. |
| 1916 | imitation_christ | 66 | Book 3, Chapter 29: How when tribulation cometh we must call upon and bless God | Job 1:21 | Blessed be thy name, O Lord, for evermore, who hast willed this temptation and trouble to come upon me. |
| 1917 | imitation_christ | 67 | Book 3, Chapter 30: Of seeking divine help, and the confidence of obtaining grace | Nahum 1:7 | I the Lord am a stronghold in the day of trouble. Come unto Me, when it is not well with thee. |
| 1918 | imitation_christ | 68 | Book 3, Chapter 31: Of the neglect of every creature, that the Creator may be found | Psalm 55:6 | Oh that I had wings like a dove, for then would I flee away and be at rest. |
| 1919 | imitation_christ | 69 | Book 3, Chapter 32: Of self-denial and the casting away all selfishness | Matthew 16:24 | thou canst not possess perfect liberty unless thou altogether deny thyself. |
| 1920 | imitation_christ | 70 | Book 3, Chapter 33: Of instability of the heart, and of directing the aim towards God | Matthew 6:22 | the single eye of his desire being steadfastly fixed, through the manifold changes of the world, upon Me. |
| 1921 | imitation_christ | 71 | Book 3, Chapter 34: That to him who loveth God is sweet above all things and in all things | Psalm 34:8 | They taste that the Lord is good, and whatsoever good they find in creatures, they count it all unto the praise of the Creator. |
| 1922 | imitation_christ | 72 | Book 3, Chapter 35: That there is no security against temptation in this life | Revelation 2:17 | Therefore must thou struggle bravely all thy life through, and put forth a strong hand against those things which oppose thee. For to him that overcometh is the hidden manna given |
| 1923 | imitation_christ | 73 | Book 3, Chapter 36: Against vain judgments of men | 1 Corinthians 4:3 | with him it was a very small thing that he should be judged by man's judgment. |
| 1924 | imitation_christ | 74 | Book 3, Chapter 37: Of pure and entire resignation of self, for the obtaining liberty of heart | Matthew 16:25 | lose thyself and thou shalt find Me. Stand still without all choosing and all thought of self |
| 1925 | imitation_christ | 75 | Book 3, Chapter 38: Of a good government in external things, and of having recourse to God in dangers | Joshua 9:14 | Joshua and the children of Israel were deceived by the Gibeonites, that they asked not counsel at the mouth of the Lord |
| 1926 | imitation_christ | 76 | Book 3, Chapter 39: That man must not be immersed in business | Psalm 37:5 | My Son, always commit thy cause to Me; I will dispose it aright in due time. |
| 1927 | imitation_christ | 77 | Book 3, Chapter 40: That man hath no good in himself, and nothing whereof to glory | Psalm 8:4 | Lord, what is man that Thou art mindful of him, or the son of man that Thou visitest him? |
| 1929 | imitation_christ | 79 | Book 3, Chapter 42: That our peace is not to be placed in men | Psalm 118:8 | if thou set thy peace on any person because thou hast high opinion of him, and art familiar with him, thou shalt be unstable and entangled. |
| 1930 | imitation_christ | 80 | Book 3, Chapter 43: Against vain and worldly knowledge | 1 Corinthians 4:20 | let not the fair and subtle sayings of men move thee. For the kingdom of God is not in word, but in power. |
| 1931 | imitation_christ | 81 | Book 3, Chapter 44: Of not troubling ourselves about outward things | Galatians 6:14 | esteem thyself as one dead upon the earth, and as one to whom the whole world is crucified. |
| 1932 | imitation_christ | 82 | Book 3, Chapter 45: That we must not believe everyone, and that we are prone to fall in our words | Psalm 60:11 | Lord, be thou my help in trouble, for vain is the help of man. |
| 1933 | imitation_christ | 83 | Book 3, Chapter 46: Of having confidence in God when evil words are cast at us | Proverbs 12:21 | For there shall no evil happen to the just, whatsoever may be sent to him by God - quoted in the chapter, and God is presented as the true Judge of secrets. |
| 1934 | imitation_christ | 84 | Book 3, Chapter 47: That all troubles are to be endured for the sake of eternal life | Zechariah 14:7 | Peace shall come in one day which is known to the Lord; which shall be neither day nor night - the promised end of labour and sorrow. |
| 1935 | imitation_christ | 85 | Book 3, Chapter 48: Of the day of eternity and of the straitnesses of this life | Matthew 6:21 | Where your treasure is, there will your heart be also - quoted as the rule for longing after heavenly rather than earthly things. |
| 1936 | imitation_christ | 86 | Book 3, Chapter 49: Of the desire after eternal life, and how great blessings are promised to those who strive | Philippians 1:20 | Whether by life or by death God may be ever magnified in thee - the chapter's closing aim for the soul longing for eternal life. |
| 1937 | imitation_christ | 87 | Book 3, Chapter 50: How a desolate man ought to commit himself into the hands of God | Psalm 119:71 | It is good for me, Lord, that I had been in trouble, that I may learn Thy statutes - suffering as God's discipline, endured in His hands. |
| 1938 | imitation_christ | 88 | Book 3, Chapter 51: That we must give ourselves to humble works when we are unequal to those that are lofty | Romans 8:18 | The sufferings of this present time are not worthy to be compared with the glory which shall be revealed in us - the chapter's closing word. |
| 1939 | imitation_christ | 89 | Book 3, Chapter 52: That a man ought not to reckon himself worthy of consolation, but more worthy of chastisement | Psalm 51:17 | A broken and contrite heart Thou hast never despised - humble contrition is the acceptable sacrifice of the unworthy sinner. |
| 1940 | imitation_christ | 90 | Book 3, Chapter 53: That the Grace of God doth not join itself to those who mind earthly things | 1 Peter 2:11 | Christ's faithful ones bear themselves in this world as strangers and pilgrims - grace refuses earthly consolations and attachments. |
| 1941 | imitation_christ | 91 | Book 3, Chapter 54: Of the diverse motions of Nature and of Grace | Galatians 5:17 | Nature draweth away and hath self for her end, while Grace walketh in simplicity for God's sake - the whole chapter contrasts fleshly nature with grace. |
| 1942 | imitation_christ | 92 | Book 3, Chapter 55: Of the corruption of Nature and the efficacy of Divine Grace | 2 Corinthians 12:9 | Thy grace is sufficient for me - grace alone conquers corrupt nature and suffices amid temptation and tribulation. |
| 1943 | imitation_christ | 93 | Book 3, Chapter 56: That we ought to deny ourselves, and to imitate Christ by means of the Cross | John 14:6 | Follow Me: I am the way, the truth, and the life - quoted and expounded at length as the path of self-denial and the cross. |
| 1944 | imitation_christ | 94 | Book 3, Chapter 57: That a man must not be too much cast down when he falleth into some faults | Proverbs 24:16 | Bear patiently when tribulation toucheth thee; I am He who lifteth up the mourners - the just man falls yet is raised up again. |
| 1945 | imitation_christ | 95 | Book 3, Chapter 58: Of deeper matters, and God’s hidden judgments which are not to be inquired into | Psalm 119:137 | Just art Thou, O Lord, and true is Thy judgment - the prescribed answer to questions about God's hidden judgments. |
| 1946 | imitation_christ | 96 | Book 3, Chapter 59: That all hope and trust is to be fixed in God alone | Psalm 141:8 | Mine eyes look unto Thee, in Thee is my trust, O my God, Father of mercies - all hope and refuge fixed in God alone. |
| 1947 | imitation_christ | 97 | Book 4, Chapter 1: With how great reverence Christ must be received | Matthew 11:28 | Come unto Me, all that labour and are heavy laden, and I will refresh you - Christ's invitation to the Sacrament, quoted twice. |
| 1948 | imitation_christ | 98 | Book 4, Chapter 2: That the greatness and charity of God is shown to men in the Sacrament | John 6:51 | Thou givest Thyself for food, the living bread, which didst descend from heaven, and giveth life to the world. |
| 1949 | imitation_christ | 99 | Book 4, Chapter 3: That it is profitable to Communicate often | Matthew 15:32 | I will not send them away fasting to their own homes, lest they faint by the way - the reason given for communicating often. |
| 1950 | imitation_christ | 100 | Book 4, Chapter 4: That many good gifts are bestowed upon those who Communicate devoutly | Matthew 11:28 | Come unto me, all ye that are weary and heavy laden, and I will refresh you - the closing invitation, source of the Sacrament's gifts. |
| 1953 | imitation_christ | 103 | Book 4, Chapter 7: Of the examination of conscience, and purpose of amendment | Ezekiel 18:23 | As I live, saith the Lord, I have no pleasure in the death of a sinner, but rather that he should be converted, and live. |
| 1954 | imitation_christ | 104 | Book 4, Chapter 8: Of the oblation of Christ upon the cross, and of resignation of self | Luke 14:33 | Except a man forsake all, he cannot be My disciple - freewill offering of self after Christ's self-offering on the cross. |
| 1955 | imitation_christ | 105 | Book 4, Chapter 9: That we ought to offer ourselves and all that is ours to God, and to pray for all | 1 Chronicles 29:11 | Lord, all that is in the heaven and in the earth is Thine - the opening words of the offering of self and all things to God. |
| 1957 | imitation_christ | 107 | Book 4, Chapter 11: That the Body and Blood of Christ and the Holy Scriptures are most necessary to a faithful soul | Psalm 119:105 | Thou hast set Thy Word for a lantern to my feet - Scripture as the light alongside the Sacrament as the bread of life, the two tables. |
| 1958 | imitation_christ | 108 | Book 4, Chapter 12: That he who is about to Communicate with Christ ought to prepare himself with great diligence | Mark 14:15 | Prepare for Me the larger upper room furnished, and I will keep the Passover at thy house with my disciples - prepare the heart for Christ. |
| 1959 | imitation_christ | 109 | Book 4, Chapter 13: That the devout soul ought with the whole heart to yearn after union with Christ in the Sacrament | John 15:4 | Thou in me, and I in Thee - the soul's yearning to be wholly united to Christ in the Sacrament. |
| 1960 | imitation_christ | 110 | Book 4, Chapter 14: Of the fervent desire of certain devout persons to receive the Body and Blood of Christ | Luke 24:32 | They verily know their Lord in the breaking of bread, whose heart so ardently burneth within them when Jesus walketh with them by the way. |
| 1963 | imitation_christ | 113 | Book 4, Chapter 17: Of fervent love and vehement desire of receiving Christ | Luke 1:38 | Behold the handmaid of the Lord; be it unto me according to thy word - Mary's reception of Christ held up as the model of fervent desire. |
| 1964 | imitation_christ | 114 | Book 4, Chapter 18: That a man should not be a curious searcher of the Sacrament, but a humble imitator of Christ, submitting his sense to holy faith | Proverbs 25:27 | He that is a searcher of Majesty shall be oppressed by the glory thereof - do not curiously search the Sacrament; submit sense to faith. |

## Flagged rows (anchor left empty)

| id | source | day | title | reason |
|---|---|---|---|---|
| 1831 | practice_presence | 1 | Preface | Preface only: biographical/editorial introduction to Brother Lawrence; no Scripture quoted and no single verse expounded. |
| 1832 | practice_presence | 2 | First Conversation | General counsel on continual conversation with God, faith and resignation; no verse quoted and no single verse clearly expounded. |
| 1834 | practice_presence | 4 | Third Conversation | General teaching on faith, trust and perfect resignation; no verse quoted and no single verse clearly expounded. |
| 1837 | practice_presence | 7 | Second Letter | Autobiographical account of his method and inward state; no verse quoted and no single verse clearly expounded. |
| 1838 | practice_presence | 8 | Third Letter | General counsel to a soldier to remember God often in danger; no verse quoted and no single verse clearly expounded. |
| 1839 | practice_presence | 9 | Fourth Letter | General teaching on the Divine Presence and God's infinite treasure; the storm-calming image is incidental, not the entry's subject. |
| 1840 | practice_presence | 10 | Fifth Letter | General counsel that the heart must be empty for God alone and on continual conversation; no verse quoted or clearly expounded. |
| 1841 | practice_presence | 11 | Sixth Letter | General counsel on retiring with God in the soul and persevering in His presence; no verse quoted or clearly expounded. |
| 1842 | practice_presence | 12 | Seventh Letter | General counsel on brief remembrance of God in daily life; no verse quoted and no single verse clearly expounded. |
| 1843 | practice_presence | 13 | Eighth Letter | Counsel on wandering thoughts in prayer; no verse quoted and no single verse clearly expounded. |
| 1845 | practice_presence | 15 | Tenth Letter | General counsel on trust in God and thinking often on Him; no verse quoted and no single verse clearly expounded. |
| 1846 | practice_presence | 16 | Eleventh Letter | General counsel on suffering and sickness as from God's hand; no verse quoted and no single verse clearly expounded. |
| 1847 | practice_presence | 17 | Twelfth Letter | General counsel on enduring pain and faith as support in suffering; no verse quoted or clearly expounded. |
| 1848 | practice_presence | 18 | Thirteenth Letter | General counsel on resignation to God's providence in sickness; no verse quoted or clearly expounded. |
| 1858 | imitation_christ | 8 | Book 1, Chapter 8: Of the danger of too much familiarity | Counsel on guarding the heart and choosing company; no verse quoted and no single verse clearly expounded. |
| 1861 | imitation_christ | 11 | Book 1, Chapter 11: Of seeking peace of mind and of spiritual progress | General teaching on peace and spiritual progress; the beatitude-style line blends verses and the axe image is incidental. |
| 1874 | imitation_christ | 24 | Book 1, Chapter 24: Of the judgment and punishment of the wicked | FLAGGED: body footnotes and quotes Wisdom 5:1 ('the righteous man stand in great boldness before such as have afflicted him'), but Wisdom is deuterocanonical and does not parse in the table's canon (no existing anchor uses it); no Protestant-canon verse is clearly expounded. |
| 1898 | imitation_christ | 48 | Book 3, Chapter 11: That the desires of the heart are to be examined and governed | No Scripture quoted or cited in this chapter; submitting desires to God's will fits several verses (Romans 12:2, Matthew 26:39) with no clear single one - flagged rather than guessed |
| 1913 | imitation_christ | 63 | Book 3, Chapter 26: Of the exaltation of a free spirit, which humble prayer more deserveth than doth frequent reading | No explicit Scripture quotation; liberty-of-spirit/detachment theme matches several verses loosely (Gal 5:1, 2 Cor 3:17) with none clearly expounded - flagged rather than guessed. |
| 1928 | imitation_christ | 78 | Book 3, Chapter 41: Of contempt of all temporal honour | No explicit Scripture quotation; honour/contempt theme matches several verses loosely (Luke 14:11, Col 3:2, 1 Pet 5:6) with none clearly expounded - flagged rather than guessed. |
| 1951 | imitation_christ | 101 | Book 4, Chapter 5: Of the dignity of this Sacrament, and of the office of the priest | FLAGGED: no Scripture is quoted or cited anywhere in the chapter; it expounds the dignity of the priestly office in general terms only. |
| 1952 | imitation_christ | 102 | Book 4, Chapter 6: An inquiry concerning preparation for Communion | FLAGGED: the whole chapter is a short question asking how to prepare for Communion; no verse is quoted, cited, or expounded. |
| 1956 | imitation_christ | 106 | Book 4, Chapter 10: That Holy Communion is not lightly to be omitted | FLAGGED: no verse is quoted or expounded; the only scriptural touch is an incidental allusion to Satan among the sons of God in Job. |
| 1961 | imitation_christ | 111 | Book 4, Chapter 15: That the grace of devotion is acquired by humility and self-denial | FLAGGED: the only citation is chapter-level (2 Kings 4, empty vessels) with no verse quoted, and a passing Isaiah 60:5 flourish; no single verse is the chapter's subject. |
| 1962 | imitation_christ | 112 | Book 4, Chapter 16: That we ought to lay open our necessities to Christ and to require His Grace | FLAGGED: a prayer laying necessities before Christ with no Scripture quoted, cited, or clearly expounded; no single verse is supportable. |

## Judgment calls worth knowing
- **1857 (Bk 1, Ch 7):** the quoted wording ("God resisteth the proud, and giveth grace unto the
  humble") is identical in James 4:6 and 1 Peter 5:5; anchored James 4:6 as the more standard source.
- **1889 (Bk 3, Ch 2):** anchored 1 Samuel 3:9 per the chapter's footnote; the spoken words also
  appear in 3:10 — either verse is defensible.
- **1899 (Bk 3, Ch 12):** the body footnotes Sirach 18:30 and Psalm 37:4; anchored Psalm 37:4,
  since Sirach is outside the canon Phos draws on.
- **1902 (Bk 3, Ch 15):** anchored Luke 22:42 (the chapter expounds resigning every desire to God's
  will) over the footnoted Psalm 4:8, which is a closing flourish, not the chapter's subject.
- **1914 / 1919:** both quote "Renounce all things, and thou shalt find all things"; anchored 1914
  to Luke 14:33 and 1919 to Matthew 16:24 (its opening line on self-denial).
- **1941 (Bk 3, Ch 54) and 1944 (Bk 3, Ch 57):** no citation in the text; anchored on the chapter's
  sustained subject (Galatians 5:17 flesh-vs-grace; Proverbs 24:16 the just man falling and rising).
- **1950 and 1947** both anchor Matthew 11:28 ("Come unto me, all ye that labour"); different chapters,
  same verse — allowed, the anchor is per-row.
