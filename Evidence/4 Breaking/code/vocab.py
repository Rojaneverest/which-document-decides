"""Words for the fictional organisations: three settings, their numeric items, and the sentences that fill routine documents.

Everything here is invented. Figures are drawn at random, so nothing can be known from training data.
An item is (id, label, formal sentence, clause for use after "that", unit, possible figures). {v} is the figure with its unit.
"""

DAYS, HOURS, MINUTES, MONTHS, USD, PCT, MM, METRES, DB = "days", "hours", "minutes", "months", "$", "%", "mm", "metres", "decibels"


def steps(a, b, s=1):
    return list(range(a, b + 1, s))


TENTHS = [x / 10 for x in range(11, 100)]

CONTRACT = dict(
    key="contract", base="Service Agreement", change="Amendment", changes="Amendments", site="depot", sites="depots",
    signed="signed", signed_by="signed by both parties", unsigned="not signed by both parties",
    signer_lines=("Signed for the Client", "Signed for the Provider"), waiting=("the Client's signature", "the Provider's signature"),
    parties="between {org1} (the Client) and {org2} (the Provider)",
    org_tail=("Logistics", "Foods", "Homeware", "Outfitters", "Paper Company", "Wholesale"),
    org2_tail=("Systems", "Data Services", "Scanning", "Support Group", "Technologies", "Operations"),
    roles=("Operations Director", "Account Manager", "Depot Manager", "Finance Lead", "Service Coordinator", "Stock Controller",
           "Contracts Officer", "Support Lead"),
    informal=("notes", "email", "report", "slides", "chat", "help"), report="WEEKLY SERVICE REPORT", notes="MEETING NOTES",
    slides="SLIDES FOR THE QUARTERLY REVIEW",
    items=[
        ("pay", "invoice payment period", "The Client pays each undisputed invoice within {v} of receiving it.",
         "undisputed invoices are paid within {v} of receipt", DAYS, steps(10, 99)),
        ("incident", "incident notice period", "The Provider reports a service incident within {v} of noticing it.",
         "service incidents are reported within {v} of being noticed", HOURS, steps(3, 96)),
        ("fee", "monthly service fee", "The service fee is {v} a month for each depot.",
         "the service fee is {v} a month for each depot", USD, steps(4050, 17950, 50)),
        ("keep", "job record retention period", "The Provider keeps job records for {v} after a job closes.",
         "job records are kept for {v} after a job closes", MONTHS, steps(7, 96)),
        ("exit", "depot exit notice", "Either party may end service at a depot by giving {v} of written notice.",
         "service at a depot can be ended with {v} of written notice", DAYS, steps(21, 180)),
        ("credit", "late delivery credit", "The Provider credits {v} of the monthly fee for each late delivery.",
         "each late delivery earns a credit of {v} of the monthly fee", PCT, TENTHS),
        ("extract", "stock extract interval", "The Provider sends a full stock extract every {v}.",
         "a full stock extract is sent every {v}", HOURS, steps(3, 72)),
        ("support", "urgent support response time", "The Provider answers urgent support calls within {v}.",
         "urgent support calls are answered within {v}", MINUTES, steps(8, 180)),
        ("spare", "spare scanner stock", "The Provider keeps at least {v} in reserve at each depot.",
         "at least {v} are kept in reserve at each depot", "spare scanners", steps(5, 80)),
        ("cap", "liability limit", "The Provider's liability is limited to {v} for each event.",
         "liability is limited to {v} for each event", USD, steps(105000, 945000, 5000)),
    ],
    tasks=("recount the returned pallets", "label the new racking", "update the driver rota", "test the handheld scanners",
           "clear the backlog of proof-of-delivery slips", "book the forklift service", "check the loading bay lights",
           "send the revised floor plan", "collect the old batteries", "set up accounts for the new starters",
           "review the packing instructions", "archive last year's job sheets", "replace the worn door seals",
           "confirm the holiday cover", "tidy the shared folder", "arrange a visit from the racking inspector",
           "reprint the aisle signs", "order more shrink wrap", "walk the yard with the night supervisor",
           "compare the two label printers", "finish the stock count in aisle nine", "move the spare cages outside",
           "write up the near miss from Tuesday", "renew the gate passes"),
    events=("the second loading door is sticking again", "the night shift finished the count ahead of plan",
            "a pallet of returns arrived without paperwork", "the new labels scan on the first attempt",
            "two drivers asked for later start times", "the break room move went well", "the yard was icy before dawn",
            "the printer near goods-in has been replaced", "the trainee completed the yard induction",
            "the Wi-Fi dropped out for part of the afternoon", "the cages were left in the fire lane",
            "a customer praised the packing", "the forklift charger was repaired", "the overnight trailer arrived early",
            "the canteen supplier changed the delivery slot", "the racking inspector found one bent upright",
            "the returns area is full", "the rota clash has been sorted out", "the barcode samples arrived",
            "the cleaners asked for access to the mezzanine"),
    reasons=("the parts have not arrived", "the area is still blocked", "half the team is on leave", "the supplier has not replied",
             "the drawings are out of date", "the system was down that morning", "the trailer came in late",
             "the forms were filled in by hand", "nobody had the key to the cage", "the weather held up the yard work",
             "we are waiting for a quote", "the old labels have to be used up first"),
)

CLINIC = dict(
    key="clinic", base="Operations Policy", change="Policy Revision", changes="Policy Revisions", site="clinic", sites="clinics",
    signed="approved", signed_by="approved by both the Committee Chair and the Medical Director",
    unsigned="not approved by both the Committee Chair and the Medical Director",
    signer_lines=("Approved by the Committee Chair", "Approved by the Medical Director"),
    waiting=("the Committee Chair's approval", "the Medical Director's approval"),
    parties="of {org1}",
    org_tail=("Community Clinics", "Health Centres", "Family Practices", "Care Group", "Clinics Network", "Walk-in Centres"),
    org2_tail=("Supplies", "Facilities", "Transport", "Records Service", "Laundry", "Maintenance"),
    roles=("Practice Manager", "Lead Nurse", "Front Desk Lead", "Facilities Officer", "Training Coordinator", "Records Clerk",
           "Duty Manager", "Stores Officer"),
    informal=("notes", "email", "slides", "help", "chat", "report"), report="WEEKLY CLINIC ROUND-UP", notes="HUDDLE NOTES",
    slides="SLIDES FOR STAFF INDUCTION",
    items=[
        ("handover", "hand-over record deadline", "The outgoing lead completes the hand-over record within {v} of the end of a shift.",
         "the hand-over record is completed within {v} of the end of a shift", MINUTES, steps(11, 180)),
        ("fridge", "storage fridge check interval", "Staff log the storage fridge temperature every {v}.",
         "the storage fridge temperature is logged every {v}", MINUTES, steps(35, 480, 5)),
        ("referral", "referral acknowledgement time", "The front desk acknowledges each referral within {v}.",
         "each referral is acknowledged within {v}", HOURS, steps(3, 96)),
        ("packs", "dressing pack stock level", "Each clinic keeps at least {v} on the shelf.",
         "at least {v} are kept on the shelf at each clinic", "dressing packs", steps(21, 240)),
        ("refresher", "safety refresher interval", "Staff repeat the safety refresher every {v}.",
         "staff repeat the safety refresher every {v}", MONTHS, steps(4, 60)),
        ("inspect", "equipment inspection interval", "Portable equipment is inspected every {v}.",
         "portable equipment is inspected every {v}", DAYS, steps(21, 365)),
        ("form", "incident form deadline", "An incident form is filed within {v} of the event.",
         "an incident form is filed within {v} of the event", HOURS, steps(3, 96)),
        ("scan", "paper record scanning deadline", "Paper records are scanned within {v} of a visit.",
         "paper records are scanned within {v} of a visit", DAYS, steps(3, 75)),
        ("cash", "petty cash limit", "A clinic holds no more than {v} in petty cash.",
         "a clinic holds no more than {v} in petty cash", USD, steps(110, 1990, 10)),
        ("remind", "appointment reminder lead time", "Appointment reminders go out {v} before the visit.",
         "appointment reminders go out {v} before the visit", HOURS, steps(13, 168)),
    ],
    tasks=("restock the leaflet rack", "check the waiting room chairs", "update the staff photo board", "test the call bells",
           "sort the lost property box", "book the window cleaner", "file the visitor badges", "replace the kettle",
           "arrange cover for the front desk", "tidy the linen cupboard", "print new door signs", "order more hand towels",
           "clean out the shared fridge", "set up the meeting room screen", "review the phone script", "renew the parking permits",
           "collect the old monitors", "label the storage shelves", "confirm the bank holiday rota", "water the plants in reception",
           "check the fire door closers", "send out the induction pack", "move the notice board", "book the fire drill"),
    events=("the new reception chairs arrived", "the phones were busy before lunch", "a visitor left a kind note",
            "the car park barrier is stuck open", "the trainee finished the first week", "the lift was out of use on Monday",
            "the heating came on early", "the waiting room was repainted", "the post arrived after closing",
            "two volunteers joined the welcome desk", "the printer ran out of toner", "the courier came to the wrong door",
            "the meeting room was double booked", "the blinds in room four were repaired", "the recycling was missed",
            "the new badges were handed out", "the toy box has been cleaned", "the staff survey closed",
            "a tap is leaking in the staff room", "the evening session was quiet"),
    reasons=("the parts are on order", "the room is in use all week", "two people are on leave", "the supplier has not called back",
             "the old stock has to go first", "the keys were at another site", "the delivery came late",
             "the form was filled in by hand", "the contractor had the wrong address", "the screen would not connect",
             "we are waiting for a quote", "the cupboard is still full"),
)

WORKS = dict(
    key="works", base="Works Specification", change="Change Order", changes="Change Orders", site="block", sites="blocks",
    signed="signed", signed_by="signed by both the Employer and the Contractor",
    unsigned="not signed by both the Employer and the Contractor",
    signer_lines=("Signed for the Employer", "Signed for the Contractor"),
    waiting=("the Employer's signature", "the Contractor's signature"),
    parties="for {org1} (the Employer) and {org2} (the Contractor)",
    org_tail=("Housing Trust", "College", "Estates", "Council Homes", "Property Group", "Student Living"),
    org2_tail=("Construction", "Builders", "Contracting", "Building Company", "Civil Works", "Interiors"),
    roles=("Project Manager", "Site Manager", "Quantity Surveyor", "Safety Officer", "Design Coordinator", "Foreman",
           "Document Controller", "Planner"),
    informal=("notes", "email", "report", "chat", "slides", "help"), report="DAILY SITE REPORT", notes="SITE MEETING MINUTES",
    slides="SLIDES FOR THE SITE INDUCTION",
    items=[
        ("cure", "slab curing period", "Floor slabs cure for {v} before they carry any load.",
         "floor slabs cure for {v} before they carry any load", DAYS, steps(4, 60)),
        ("screed", "floor screed thickness", "Floor screed is laid {v} thick.", "floor screed is laid {v} thick", MM, steps(26, 140)),
        ("crane", "crane exclusion distance", "Nobody stands within {v} of the crane while it is lifting.",
         "nobody stands within {v} of the crane while it is lifting", METRES, steps(5, 70)),
        ("booking", "delivery booking notice", "Suppliers book deliveries at least {v} ahead.",
         "suppliers book deliveries at least {v} ahead", HOURS, steps(7, 120)),
        ("retention", "retention percentage", "The Employer holds back {v} of each interim payment.",
         "the Employer holds back {v} of each interim payment", PCT, TENTHS),
        ("delay", "daily delay charge", "The Contractor pays {v} for each day of late completion.",
         "the Contractor pays {v} for each day of late completion", USD, steps(550, 9450, 50)),
        ("primer", "primer drying time", "Primer dries for {v} before the next coat.",
         "primer dries for {v} before the next coat", HOURS, steps(5, 96)),
        ("scaffold", "scaffold inspection interval", "Scaffolding is inspected every {v}.",
         "scaffolding is inspected every {v}", DAYS, steps(4, 60)),
        ("noise", "boundary noise limit", "Noise at the site boundary stays at or below {v}.",
         "noise at the site boundary stays at or below {v}", DB, steps(51, 99)),
        ("bolt", "anchor bolt spacing", "Anchor bolts are set {v} apart.", "anchor bolts are set {v} apart", MM, steps(155, 900, 5)),
    ],
    tasks=("clear the west stairwell", "fence off the trial hole", "check the temporary lighting", "update the lifting plan board",
           "return the hired generator", "mark out the door openings", "sweep the access road", "photograph the ceiling voids",
           "move the welfare cabin", "seal the roof light", "book the skip exchange", "count the window frames",
           "protect the new handrails", "send the sample tiles", "tie in the drain at the gate", "recheck the setting-out points",
           "store the insulation under cover", "refill the first aid boxes", "walk the roof with the inspector",
           "replace the torn netting", "list the snags on the top floor", "dry out the plant room", "renew the street permit",
           "stack the spare blocks by the gate"),
    events=("rain stopped work after lunch", "the window frames arrived a day early", "the lift shaft was signed off as clean",
            "a delivery went to the wrong gate", "the plasterers started on the top floor", "the neighbour asked about parking",
            "the site radio was replaced", "the drains passed the water test", "two electricians joined the crew",
            "the hoarding blew loose overnight", "the sample panel was approved by the architect", "the skip was full by noon",
            "the new starters finished induction", "a cable drum was left on the path", "the roofers finished the north side",
            "the inspector came a day late", "the concrete wagon got stuck at the ramp", "the tile samples look too dark",
            "the temporary power tripped twice", "the kitchen units are stored on site"),
    reasons=("the frames have not arrived", "the ground is still wet", "the crew is short this week", "the supplier has not replied",
             "the drawing was an old issue", "the hoist was out of use", "the wagon came late", "the forms were filled in by hand",
             "the gate was locked", "the wind was too strong for lifting", "we are waiting for a quote", "the area is being painted"),
)

SETTINGS = (CONTRACT, CLINIC, WORKS)

WHEN = ("before the end of the week", "on Monday morning", "by Friday", "after the next delivery", "this afternoon", "next week",
        "before the holiday", "once the area is clear", "first thing tomorrow", "at the start of the late shift", "in the coming days",
        "before the next meeting", "by the end of the month", "when the new stock comes in", "on the quiet day", "as soon as possible")

FIRST = ("Amara Bruno Celia Dmitri Elif Farid Greta Hiro Ines Jonas Kavya Leopold Marta Nnamdi Oksana Pedro Quinn Rosa Stellan Tamsin "
         "Umar Vera Wendell Ximena Yusuf Zofia Anders Bettina Callum Delphine Emeka Fiona Gustav Helene Idris Jovana Kenji Liesl "
         "Magnus Nadia").split()
LAST = ("Abara Bellamy Castellan Dovrak Eriksen Fontaine Galloway Hartono Ibsen Jankowski Kessler Lindqvist Moreau Nakagawa Okonjo "
        "Pemberton Quiroga Rasmussen Sandoval Thornbury Ueda Varga Whitlock Yilmaz Zielinski Ashdown Brannigan Corwin Drummond "
        "Esposito Farrow Grimaldi Holloway Iversen Jessup Kowalczyk Larkspur Mbeki Norling Oduya").split()
ORG = ("Aldermoor Brackenridge Caldervane Dunmarrow Elmsworth Farrowgate Glenhollow Hartsmere Inverlund Kestrelby Larchford Merrowdale "
       "Netherwick Oakhaven Pellbrook Quillmere Ravensholt Silverbeck Thistledown Umberfield Vantry Westerlow Yarrowby "
       "Ashcombe").split()
PLACES = ("Harbour", "Northgate", "Millfield", "Eastwick", "Quarry Road", "Linden", "Saltmarsh", "Fairview", "Tanner Street", "Ridgeway",
          "Bellhaven", "Cooper Lane", "Larkhill", "Station Road", "Westbourne", "Orchard")
