# SPDX-License-Identifier: CC0-1.0
"""reg_products.py: every kind of product the designs are published for, by class of WIPO's Locarno Classification
(the international list of product classes for registered designs). make_register.py puts this list on every sheet
and writes it to catalogue/products.csv.

Class numbers, headings and product names checked 23 Dec 2026 on WIPO's site, locpub.wipo.int, against the 16th edition
(in force from 1 Jan 2027; page last modified 14 Dec 2026). The 15th edition (to 31 Dec 2026) has the same subclass
numbers. A name with a star in front is not on WIPO's own list of goods: it is placed in the closest
subclass. The stars are left off the sheets.
"""

EDITION = "WIPO's Locarno Classification, 16th edition, in force from 1 Jan 2027"
CHECKED = '23 Dec 2026'
MAIN = ['01-01', '07-01', '07-10', '09-01', '09-03', '09-05']    # the ice itself, what it holds and what it is packed in

SCOPE = ('This design is published as the look of a piece of ice, a drinking vessel and a beverage container, and of every other product '
         'listed here. It is published as a whole and part by part (the body, the pattern, and any band, plaque, seal or panel by itself), '
         'at any size, in any material, colour or finish, hollow or solid, open or closed, with the pattern raised or cut in, on an egg, '
         'a ball or any other body, or laid flat. It is also published as the look of any mould, insert or stamp that makes it.')

# (class, short title, [(subclass, WIPO's heading, 'product, product, ...'), ...])
PRODUCTS = [
    (1, 'food', [
        ('01-01', "Bakers' products, biscuits, pastry, pasta and other cereal products, chocolates, confectionery, ices",
         '*piece of ice for drinks, *ice ball, *ice egg, *ice cube, *ice shell, ice cream, sorbet, chocolate, praline, chocolate figurine, *chocolate egg, '
         'sweet, lollipop, marshmallow, fruit gum, cake, biscuit, gingerbread'),
        ('01-02', 'Fruit, vegetables and products made from fruits and vegetables', 'fruit, preformed vegetable product'),
        ('01-03', 'Cheeses, butter and butter substitutes, other dairy produce', 'butter, cheese'),
        ('01-04', "Butchers' meat (including pork products), fish", 'meatball, preformed meat product, preformed fish product'),
        ('01-05', 'Tofu and tofu products', 'tofu'),
        ('01-06', 'Animal foodstuffs', 'dry pet food, dog biscuit, bread for birds'),
        ('01-99', 'Miscellaneous', 'sugar cube, stock cube, tea, sushi')]),
    (2, 'clothing and haberdashery', [
        ('02-01', 'Undergarments, lingerie, corsets, brassières, nightwear', 'nightwear'),
        ('02-02', 'Garments', '*garment'),
        ('02-03', 'Headwear', 'hat, cap, helmet'),
        ('02-04', 'Footwear, socks and stockings', 'footwear, sock'),
        ('02-05', 'Neckties, scarves, neckerchiefs and handkerchiefs', 'scarf, necktie, handkerchief'),
        ('02-06', 'Gloves', 'glove'),
        ('02-07', 'Haberdashery and clothing accessories',
         'button, cuff link, hat pin, tie pin, zip pull, cord stopper, sequin, darning ball, shoe decoration')]),
    (3, 'travel goods and personal belongings', [
        ('03-01', 'Trunks, suitcases, briefcases, handbags, keyholders, cases specially designed for their contents, wallets and similar articles',
         'key ring, key fob, money box, jewel box, casket, handbag, clutch bag, purse, pillbox, vanity case, telephone case'),
        ('03-03', 'Umbrellas, parasols, sunshades and walking sticks', 'umbrella, umbrella handle, parasol, walking stick'),
        ('03-04', 'Fans', 'hand fan')]),
    (4, 'brushware', [
        ('04-02', 'Brushes for personal grooming, clothes brushes and shoe brushes', 'hair brush, cosmetic brush, shaving brush')]),
    (5, 'textiles and sheet material', [
        ('05-02', 'Lace', 'lace'),
        ('05-03', 'Embroidery', 'embroidery'),
        ('05-04', 'Ribbons, braids and other decorative trimmings', 'ribbon, braid, pompon, tassel'),
        ('05-05', 'Textile fabrics', 'fabric'),
        ('05-06', 'Artificial or natural sheet material', 'wallpaper, wrapping paper, imitation leather, laminate, aluminium foil')]),
    (6, 'furnishing', [
        ('06-01', 'Seats', 'ball seat, pouffe, beanbag seat, stool, seat'),
        ('06-03', 'Tables and similar furniture', 'table'),
        ('06-04', 'Storage furniture', 'drinks cabinet, storage box, crematory urn'),
        ('06-06', 'Other furniture and furniture parts', 'furniture foot, book end, flower stand, furniture moulding'),
        ('06-07', 'Mirrors and frames', 'mirror, picture frame, photograph stand'),
        ('06-09', 'Mattresses and cushions', 'cushion, pillow'),
        ('06-10', 'Curtains and indoor blinds', 'curtain, blind'),
        ('06-11', 'Carpets, mats and rugs', 'carpet, rug, doormat'),
        ('06-12', 'Tapestries', 'tapestry'),
        ('06-13', 'Blankets and other covering materials, household linen and napery',
         'tablecloth, table mat, napkin, towel, blanket, bedspread, cushion cover')]),
    (7, 'household goods', [
        ('07-01', 'China, glassware, dishes and other articles of a similar nature',
         '*drinking vessel, *beverage serving vessel, cup, drinking glass, goblet, beaker, mug, drinking bowl, disposable drinking cup, shaker, jug, carafe, '
         'wine decanter, reusable water bottle, teapot, bowl, sugar bowl, jar, egg cup, lid for a drinking vessel, ice bucket, champagne bucket, wine cooler, dish, plate'),
        ('07-02', 'Cooking appliances, utensils and containers',
         'cookery mould, baking or confectionery mould, tea infuser, kettle, coffee maker, egg boiler'),
        ('07-03', 'Table cutlery', 'handle for table cutlery'),
        ('07-04', 'Appliances and utensils, hand-operated, for preparing food or drink',
         'cookie cutter, vessel for making ice cream, pestle, mortar, juice squeezer'),
        ('07-05', 'Flat-irons, and washing, cleaning and drying equipment', 'laundry ball, dosage container for a washing agent, sponge'),
        ('07-06', 'Other kitchen and table utensils',
         'salt cellar, pepper pot, cruet, condiment holder, wine stopper, bottle opener, napkin ring, coaster, trivet, swizzle stick, food dome'),
        ('07-07', 'Other household receptacles', 'food storage container, spice box, lunch box, bread bin'),
        ('07-08', 'Fireplace implements', 'firedog, fireplace screen'),
        ('07-09', 'Stands and holders for household appliances and utensils',
         'holder for drinking cups or glasses, bottle stand, napkin holder, beverage capsule holder'),
        ('07-10', 'Cooling and freezing devices, insulating containers',
         '*ice ball mould, *ice egg mould, ice cube tray, reusable ice cube, freezer block, cooling stick, cold pack, vacuum flask, insulating pot, insulating box, cool box'),
        ('07-99', 'Miscellaneous', 'serving tray, funnel, ice cream scoop, watering device for plants, hot water bottle')]),
    (8, 'tools and hardware', [
        ('08-05', 'Other tools and implements', '*casting mould, *mould insert, soap mould, mould for logos, ingot mould, watering can'),
        ('08-06', 'Handles, knobs and hinges', 'doorknob, drawer knob, door handle, furniture handle, doorbell push'),
        ('08-07', 'Locking or closing devices', 'padlock'),
        ('08-08', 'Fastening, supporting or mounting devices not included in other classes', 'coat hook, coat peg, plant hanger'),
        ('08-09', 'Metal fittings and mountings for doors, windows and furniture, and similar articles, not included in other classes or subclasses',
         'door stop, lock rosette, furniture fitting'),
        ('08-11', 'Hardware for curtains', 'curtain pole finial, curtain pull')]),
    (9, 'packaging and containers', [
        ('09-01', 'Bottles, flasks, pots, carboys, demijohns, and pressurized containers',
         '*beverage container, beverage bottle, bottle, *flask, carboy, demijohn, jar, pot, drink can, cosmetic bottle, *perfume bottle, spray bottle, packaging beaker'),
        ('09-02', 'Storage cans, drums and casks', 'canister, keg, cask'),
        ('09-03', 'Boxes, cases, containers, tin cans', 'packaging box, *gift box, tin, egg carton, food tray, sweet box, cosmetic box'),
        ('09-04', 'Hampers, crates and baskets', 'basket, hamper'),
        ('09-05', 'Bags, sachets, tubes and capsules',
         '*beverage capsule, capsule, dissolvable capsule, sachet, pouch, tube, blister pack, tea or coffee bag, bag for making ice cubes'),
        ('09-07', 'Closing means and attachments', 'bottle stopper, cork stopper, bottle cap, closure for a container, dispensing stopper')]),
    (10, 'clocks, watches and measuring instruments', [
        ('10-01', 'Clocks and alarm clocks', 'clock, alarm clock'),
        ('10-02', 'Watches and wrist watches', 'watch, pendant watch'),
        ('10-03', 'Other time-measuring instruments', 'egg timer, timer, hourglass'),
        ('10-04', 'Other measuring instruments, apparatus and devices', 'thermometer, kitchen scale'),
        ('10-06', 'Signalling apparatus and devices', 'door knocker, door chime, bell, marker buoy'),
        ('10-07', 'Casings, cases, dials, hands and all other parts and accessories of instruments for measuring, checking and signalling',
         'watch casing, dial')]),
    (11, 'adornment', [
        ('11-01', 'Jewellery', 'bead, pendant, charm, earring, brooch, finger ring, locket, precious or semi-precious stone, pearl'),
        ('11-02', 'Trinkets, table, mantel and wall ornaments, flower vases and pots',
         'trinket, table ornament, table centrepiece, mantelpiece ornament, wall ornament, figurine, statuette, sculpture, snow globe, flower vase, flowerpot, '
         'decorative bowl, incense burner, perfume burner, trophy, magnet, mobile, wind chime, ornamental glassware, bas-relief'),
        ('11-03', 'Medals and badges', 'badge, medal'),
        ('11-04', 'Artificial flowers, fruit and plants', 'artificial fruit, artificial flower'),
        ('11-05', 'Flags, festive decorations', 'Christmas tree decoration, *Easter egg decoration, festive decoration, *decorative ball, *mirror ball, *party decoration, balloon for decoration, garland'),
        ('11-99', 'Miscellaneous', 'indoor fountain, ingot')]),
    (12, 'vehicles', [
        ('12-15', 'Tyres and anti-skid chains for vehicles', 'tyre valve cap'),
        ('12-16', 'Parts, equipment and accessories for vehicles, not included in other classes or subclasses',
         'gear lever knob, hub cap, radiator cap ornament, decorative fitting for a vehicle')]),
    (13, 'electric power', [
        ('13-02', 'Power transformers, rectifiers, batteries and accumulators', 'power bank, wireless charger'),
        ('13-03', 'Equipment for distribution or control of electric power', 'push button switch, switch cover')]),
    (14, 'sound, telephone and computer equipment', [
        ('14-01', 'Equipment for the recording or reproduction of sounds or pictures', 'loudspeaker, smart speaker, headphones'),
        ('14-02', 'Data processing equipment as well as peripheral apparatus and devices', 'computer mouse'),
        ('14-03', 'Telecommunications equipment, wireless remote controls and radio amplifiers', 'radio receiver'),
        ('14-04', 'Graphical user interfaces and icons',
         'icon, animated character, graphic symbol for screen display, augmented reality graphic, *virtual or game object'),
        ('14-05', 'Recording and data storage media', 'USB memory device'),
        ('14-06', 'Holders, stands and supports for electronic equipment, not included in other classes',
         'stand for a mobile telephone, stand for a loudspeaker')]),
    (15, 'machines', [
        ('15-07', 'Refrigeration machinery and apparatus', 'ice machine, freezer'),
        ('15-09', 'Machine tools, abrading and founding machinery', 'casting machine, injection moulding machine, *mould for either')]),
    (16, 'optical apparatus', [
        ('16-06', 'Optical articles', 'magnifying glass, lens, prism')]),
    (17, 'musical instruments', [
        ('17-02', 'Wind instruments', 'ocarina, xun (egg-shaped flute)'),
        ('17-04', 'Percussion instruments', 'maraca, *egg shaker, bell, small globular bell'),
        ('17-05', 'Mechanical instruments', 'music box')]),
    (18, 'type', [
        ('18-03', 'Type and type faces', 'monogram')]),
    (19, "stationery, office, artists' and teaching materials", [
        ('19-01', 'Writing paper, cards for correspondence and announcements', 'greetings card, postcard, writing paper, envelope'),
        ('19-02', 'Office equipment', 'paperweight, rubber stamp, office seal, letter opener, money clip, pin tray'),
        ('19-04', 'Books and other objects of similar outward appearance', 'book cover, notebook, album'),
        ('19-06', 'Materials and instruments for writing by hand, for drawing, for painting, for sculpture, for engraving and for other artistic techniques',
         'pen, pencil holder, eraser, inkwell'),
        ('19-07', 'Teaching materials and apparatus', 'terrestrial globe, astronomical globe, teaching material'),
        ('19-08', 'Other printed matter', 'sticker, transfer, label, poster, letter seal, embroidery design, template for cutting'),
        ('19-99', 'Miscellaneous', 'bookmark')]),
    (20, 'sales and advertising equipment, signs', [
        ('20-01', 'Automatic vending machines', 'water dispenser'),
        ('20-02', 'Display and sales equipment', 'display stand, display unit, stand for displaying bottles'),
        ('20-03', 'Signs, signboards and advertising devices', 'advertising device, advertising balloon, shop sign, commemorative plaque')]),
    (21, 'games, toys and sports goods', [
        ('21-01', 'Games and toys',
         'toy, marble, spinning top, toy figurine, dice, jigsaw puzzle, construction toy, balloon, rattle, game piece, billiard ball, cuddly toy, scale model'),
        ('21-02', 'Gymnastics and sports apparatus and equipment',
         'sports ball, *tennis ball, *baseball, *soccer ball, *golf ball, cricket ball, croquet ball, playing bowl, *exercise ball, toy ball'),
        ('21-03', 'Other amusement and entertainment articles', 'piñata, climbing frame, amusement apparatus'),
        ('21-04', 'Tents and accessories thereof', 'tent')]),
    (22, 'targets and fishing equipment', [
        ('22-04', 'Targets and accessories', 'clay pigeon, *target ball'),
        ('22-05', 'Hunting and fishing equipment', 'fishing float, fishing lure, sinker')]),
    (23, 'water, heating, air and sanitary equipment, solid fuel', [
        ('23-01', 'Fluid distribution equipment', 'tap, tap handle, drinking fountain'),
        ('23-03', 'Heating equipment', 'brazier, garden fireplace, outdoor heater'),
        ('23-04', 'Ventilation and air-conditioning equipment', 'air humidifier, air purifier, air deodorizing apparatus'),
        ('23-05', 'Solid fuel', 'briquette'),
        ('23-06', 'Sanitary appliances for hygienic purposes', 'sink plug, shower head'),
        ('23-08', 'Other sanitary equipment and accessories, not included in other classes or subclasses', 'soap dispenser, soap dish')]),
    (24, 'medical equipment', [
        ('24-04', 'Materials for dressing wounds, nursing and medical care', 'ice bag, compress')]),
    (25, 'building units and construction elements', [
        ('25-01', 'Building materials', 'tile, brick, paving stone, architectural moulding, decorative panel, wall panel'),
        ('25-02', 'Prefabricated or pre-assembled building parts',
         'column, balustrade, bollard, dome, skylight, stained-glass window, *gate-post finial'),
        ('25-03', 'Houses, garages and other buildings', "pavilion, kiosk, monument, fountain, children's play-house")]),
    (26, 'lighting', [
        ('26-01', 'Candlesticks and candelabra', 'candle holder, candlestick, candle jar'),
        ('26-02', 'Torches, hand lamps and lanterns', 'lantern, paper lantern, sky lantern, torch'),
        ('26-03', 'Public lighting fixtures, outdoor lighting, stage lighting', 'garden lamp, swimming pool light, *disco ball'),
        ('26-04', 'Luminous sources, electric or non-electric', 'candle, tealight, electric candle, light bulb, light festoon'),
        ('26-05', 'Lamps, standard lamps, chandeliers, wall and ceiling lights, photographic and cinematographic projector lamps',
         'lamp, table lamp, night-light, floor lamp, ceiling light, chandelier'),
        ('26-07', 'Parts and accessories for lighting apparatus, not included in other classes or subclasses',
         'lamp globe, lampshade, light diffuser, lamp stand'),
        ('26-99', 'Miscellaneous', 'candle snuffer')]),
    (27, "smokers' supplies", [
        ('27-03', 'Ashtrays', 'ashtray'),
        ('27-05', 'Lighters', 'lighter'),
        ('27-06', 'Cigar cases, cigarette cases, tobacco jars and pouches', 'tobacco jar, snuffbox, humidor')]),
    (28, 'pharmaceutical, cosmetic and toilet articles', [
        ('28-01', 'Pharmaceutical products', 'capsule, tablet, lozenge, pill'),
        ('28-02', 'Cosmetic products', 'soap, *bath ball, lipstick'),
        ('28-03', 'Toilet articles and beauty parlor equipment',
         'perfume atomizer, perfume diffuser, powder compact, massage appliance, facial massager, sponge, hand mirror'),
        ('28-05', 'Air fresheners', 'air freshener'),
        ('28-06', 'Hair styling apparatus and instruments', 'hair slide, hair pin, hair fastener, comb'),
        ('28-99', 'Miscellaneous', 'block of a washing product')]),
    (29, 'fire safety', [
        ('29-01', 'Devices and equipment against fire hazards', 'fire extinguisher')]),
    (30, 'animal care', [
        ('30-02', 'Pens, cages, kennels and similar shelters', 'fish tank, aquarium'),
        ('30-03', 'Feeders and waterers', 'bird feeder, dog bowl'),
        ('30-06', 'Beds, nests and furniture for animals', 'nest, pet bed, animal casket, *crematory urn for animals'),
        ('30-07', 'Perches and other cage attachments', 'bird bath'),
        ('30-12', 'Toys and training equipment for animals', 'toy for animals')]),
    (31, 'machines for food and drink', [
        ('31-00', 'Machines and appliances for preparing food or drink, not elsewhere specified',
         'mould for chocolate and confectionery, ice cream freezer, drink preparing machine')]),
    (32, 'patterns and graphics', [
        ('32-01', 'Graphic symbols and logos, surface patterns, ornamentation', 'surface pattern, ornamentation, graphic design, graphic symbol, logo')]),
]


def names(text):
    """The products in one row, as (name, on WIPO's own list) pairs."""
    return [(p.strip().lstrip('*'), not p.strip().startswith('*')) for p in text.split(',')]


def counts():
    subs = [s for _, _, ss in PRODUCTS for s in ss]
    return len(PRODUCTS), len(subs), sum(len(names(s[2])) for s in subs)


def header_line():
    c, s, p = counts()
    return (f'Locarno classes: main classes {", ".join(MAIN[:-1])} and {MAIN[-1]}; all {c} classes, {s} subclasses, are listed under Published for '
            f'({EDITION}; the 15th edition has the same subclass numbers; checked {CHECKED})')


def sheet_lines():
    L = ['## Published for', SCOPE]
    for c, title, subs in PRODUCTS:
        L.append(f'- Class {c}, {title}: ' + '; '.join(f'{n} ' + ', '.join(p for p, _ in names(t)) for n, _, t in subs) + '.')
    return L


def csv_rows():
    rows = [('class', 'subclass', "WIPO's heading", "products on WIPO's list", 'other products, placed in the closest subclass')]
    for c, _, subs in PRODUCTS:
        for n, h, t in subs:
            ps = names(t)
            rows.append((c, n, h, ', '.join(p for p, w in ps if w), ', '.join(p for p, w in ps if not w)))
    return rows
