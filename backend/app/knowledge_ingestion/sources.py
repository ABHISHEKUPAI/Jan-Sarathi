"""Approved official source registry for Rajasthan & Jaipur pilot."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ApprovedSource:
    source_id: str
    title: str
    authority_code: str | None
    jurisdiction_code: str
    source_url: str
    source_type: str
    language: str
    version: str
    raw_content: str


APPROVED_SOURCES: list[ApprovedSource] = [
    ApprovedSource(
        source_id="RJ_SAMPARK_CITIZEN_MANUAL",
        title="Rajasthan Sampark Citizen User Manual",
        authority_code=None,
        jurisdiction_code="IN-RJ",
        source_url="https://sampark.rajasthan.gov.in/Docs/Sampark_Citizen_Manual.pdf",
        source_type="pdf",
        language="hi",
        version="2024.1",
        raw_content="""
# Chapter 1: Introduction to Rajasthan Sampark / राजस्थान संपर्क परिचय
Rajasthan Sampark is the unified public grievance redressal portal of the Government of Rajasthan. Citizens can register grievances against any state government department, public authority, or municipal body.
राजस्थान संपर्क राजस्थान सरकार का एकीकृत जन अभियोग निराकरण पोर्टल है। नागरिक राज्य सरकार के किसी भी विभाग अथवा नगर निकाय के विरुद्ध शिकायत दर्ज करा सकते हैं।

# Chapter 2: Permitted Registration Channels / शिकायत पंजीकरण के माध्यम
Citizens can lodge grievances through four official channels:
1. Online Web Portal: https://sampark.rajasthan.gov.in
2. Toll-Free Citizen Helpline: Dial 181 (available 24x7 across all districts of Rajasthan)
3. Rajasthan Sampark Mobile Application (Android / iOS)
4. Nearest e-Mitra Kiosk in rural and urban areas
नागरिक वेब पोर्टल (sampark.rajasthan.gov.in), 24 घंटे उपलब्ध टोल-फ्री हेल्पलाइन 181, मोबाइल ऐप अथवा नजदीकी ई-मित्र केंद्र से शिकायत दर्ज करा सकते हैं।

# Chapter 3: Mandatory Information Required / शिकायत हेतु आवश्यक विवरण
When registering a grievance, the citizen must provide:
- Full Name and Active Mobile Number (for OTP verification and SMS updates)
- District and Block / Local Body
- Target Department or Service Type
- Clear, factual description of the issue (up to 2000 characters)
- Relevant document, photograph, or receipt as supporting evidence
शिकायत दर्ज कराते समय नागरिक का पूरा नाम, सक्रिय मोबाइल नंबर (ओटीपी एवं एसएमएस सूचना हेतु), जिला, निकाय का नाम तथा शिकायत का स्पष्ट विवरण देना अनिवार्य है।

# Chapter 4: Grievance Tracking and Acknowledgement / शिकायत ट्रैकिंग एवं पावती
Upon successful submission, the system generates a unique 15-digit Grievance ID (Grievance Registration Number). An SMS acknowledgement is immediately dispatched to the citizen's mobile. Citizens can track progress via the portal or by calling 181 with their Grievance ID.
सफल पंजीकरण पर 15 अंकों का ग्रीवांस आईडी (Grievance ID) जारी होता है। नागरिक पोर्टल या 181 पर कॉल करके शिकायत की स्थिति ट्रैक कर सकते हैं।

# Chapter 5: Reminders and Escalation Rules / अनुस्मारक एवं अपीलीय व्यवस्था
If a registered grievance is not addressed within the documented service timeline (or within 30 days where no specific timeline exists):
1. A citizen can file a formal Reminder via the portal or 181.
2. The grievance is automatically escalated to the First Appellate Authority (Senior Departmental Officer or Additional District Collector).
3. If still unresolved, it proceeds to the District Collector or Special Monitoring Cell.
यदि निर्धारित समय में शिकायत का निवारण नहीं होता है, तो नागरिक 181 अथवा पोर्टल से रिमाइंडर दर्ज कर सकते हैं, जिससे मामला स्वतः प्रथम अपीलीय अधिकारी को अग्रेषित (escalate) हो जाता है।
""",
    ),
    ApprovedSource(
        source_id="JMC_CITIZEN_CHARTER_LIGHTING",
        title="Jaipur Municipal Corporation Citizen Charter - Street Lighting",
        authority_code="JMC_LIGHTING",
        jurisdiction_code="IN-RJ-JAI-JMC",
        source_url="https://samadhan.jaipurmc.org/CitizenCharter/StreetLight",
        source_type="citizen_charter",
        language="hi",
        version="2024.1",
        raw_content="""
# Section 1: Scope of Public Lighting Services / सार्वजनिक प्रकाश व्यवस्था
The Public Lighting Wing of Jaipur Municipal Corporation (JMC Greater and JMC Heritage) is responsible for the maintenance, repair, and replacement of all streetlights, high-mast lamps, and public park illumination on municipal roads in Jaipur.
जयपुर नगर निगम (ग्रेटर एवं हैरिटेज) की प्रकाश शाखा शहर की सभी स्ट्रीट लाइटों, खंभों, हाई-मास्ट लाइटों और सार्वजनिक पार्कों की लाइटों के संधारण एवं मरम्मत हेतु उत्तरदायी है।

# Section 2: Official Service Timelines (SLA) / सेवा निवारण समय सीमा
Under the Jaipur Municipal Corporation Citizen Charter:
- Non-functional streetlights or dark light poles: Resolution within 3 working days (72 hours).
- Loose hanging wires or sparking lamp hazards: Immediate emergency attendance within 4 hours.
- High-mast light repairs: Resolution within 5 working days.
नागरिक चार्टर के अनुसार:
- बंद या खराब स्ट्रीट लाइट (खंभा बंद): शिकायत का निस्तारण 3 कार्य दिवस (72 घंटे) में अनिवार्य है।
- ढीले लटकते तार या स्पार्किंग का खतरा: आपातकालीन स्थिति में 4 घंटे में त्वरित कार्यवाही।
- हाई-मास्ट लाइट की मरम्मत: 5 कार्य दिवस में समाधान।

# Section 3: Required Details for Complaint Registration / आवश्यक विवरण
To register a streetlight complaint on the Jaipur Samadhan Portal (samadhan.jaipurmc.org) or Helpline:
- Exact street location and nearby landmark
- Light pole number (stenciled on the pole)
- Municipal Ward Number and Zone (e.g., Ward 24, Mansarovar Zone)
- Citizen mobile number for SMS status tracking
शिकायत दर्ज कराते समय खंभा नंबर (Pole Number), वार्ड नंबर, ज़ोन तथा सटीक स्थान का पता देना आवश्यक है।

# Section 4: Helplines and Official Escalation / हेल्पलाइन एवं नियंत्रण कक्ष
- JMC Central Light Control Room Helpline: 0141-2742823 (Available 8:00 AM to 8:00 PM)
- Level 1 Officer: Assistant Engineer (Electrical)
- Level 2 Escalation Officer: Executive Engineer (Public Lighting)
केंद्रीय लाइट नियंत्रण कक्ष हेल्पलाइन नंबर 0141-2742823 (प्रातः 8 से सायं 8 बजे तक) पर संपर्क करें।
""",
    ),
    ApprovedSource(
        source_id="JMC_CITIZEN_CHARTER_SANITATION",
        title="Jaipur Municipal Corporation Citizen Charter - Solid Waste & Cleanliness",
        authority_code="JMC_SANITATION",
        jurisdiction_code="IN-RJ-JAI-JMC",
        source_url="https://samadhan.jaipurmc.org/CitizenCharter/Cleanliness",
        source_type="citizen_charter",
        language="hi",
        version="2024.1",
        raw_content="""
# Section 1: Sanitation and Solid Waste Management / स्वच्छता एवं ठोस कचरा प्रबंधन
The Health and Sanitation Wing of Jaipur Municipal Corporation oversees road sweeping, door-to-door waste collection (Hoop-trucks), public litter bins, and community garbage vatikas.
जयपुर नगर निगम स्वास्थ्य एवं सफाई शाखा शहर की सफाई व्यवस्था, डोर-टू-डोर कचरा संग्रहण (हूपर टिपर), कचरा उठाने की व्यवस्था तथा सार्वजनिक कचरा डिपो का प्रबंधन करती है।

# Section 2: Service Resolution Commitments (SLA) / सेवा निवारण समय सीमा
- Garbage pile accumulation or uncleared community vatika: Resolution within 24 hours (1 working day).
- Removal of dead stray animal (Carcass disposal): Emergency removal within 6 hours.
- Missed door-to-door collection vehicle: Inspection and clearance within 12 hours.
- Public toilet cleaning and disrepair: Resolution within 24 hours.
नागरिक चार्टर के अनुसार:
- कचरा उठाने की शिकायत, कचरे के ढेर या सफाई संबंधी शिकायत: 24 घंटे (1 कार्य दिवस) में निस्तारण अनिवार्य।
- मृत आवारा पशु हटाने की आपातकालीन सेवा: 6 घंटे में समाधान।
- हूपर गाड़ी न आने पर कचरा संग्रहण: 12 घंटे में कार्यवाही।
- सार्वजनिक शौचालय सफाई: 24 घंटे में समाधान।

# Section 3: Registration Requirements / पंजीकरण हेतु विवरण
Citizens must provide:
- Locality / Colony name and street landmark
- Municipal Ward and Zone
- Photograph of the garbage accumulation site (recommended for faster geo-tagging)
कॉलोनी का नाम, वार्ड नंबर, ज़ोन तथा कचरे के ढेर का फोटो (यदि संभव हो) संलग्न करें।

# Section 4: Contact and Escalation / संपर्क एवं नियंत्रण कक्ष
- JMC Sanitation Control Room Helpline: 0141-2741424
- Level 1: Chief Sanitation Inspector (CSI) of the respective Zone
- Level 2: Deputy Commissioner (Health & Sanitation)
सफाई नियंत्रण कक्ष हेल्पलाइन 0141-2741424 पर संपर्क करें।
""",
    ),
    ApprovedSource(
        source_id="JMC_CITIZEN_CHARTER_ROADS_DRAINAGE",
        title="Jaipur Municipal Corporation Citizen Charter - Roads & Drainage",
        authority_code="JMC_CIVIL",
        jurisdiction_code="IN-RJ-JAI-JMC",
        source_url="https://samadhan.jaipurmc.org/CitizenCharter/Roads",
        source_type="citizen_charter",
        language="hi",
        version="2024.1",
        raw_content="""
# Section 1: Municipal Roads and Storm Water Drains / सड़कें एवं बरसाती नालियां
Jaipur Municipal Corporation maintains all colony roads, sector roads under 60 feet width, footpaths, storm-water drains, and covered roadside nalas. Roads over 60 feet belong to Jaipur Development Authority (JDA) or Public Works Department (PWD).
जयपुर नगर निगम 60 फीट से कम चौड़ाई वाली सभी कॉलोनी सड़कों, नालियों तथा बरसाती नालों की मरम्मत एवं संधारण करता है।

# Section 2: Service Delivery Timelines (SLA) / सेवा समय सीमा
- Potholes and asphalt surface damage on colony roads: Inspection within 3 days; patch repair completion within 7 working days.
- Open manholes or broken drain slabs (Safety Hazard): Barricading within 2 hours; slab replacement within 24 hours.
- Clogged drain causing street waterlogging: Clearing of choked drain within 48 hours (2 working days).
नागरिक अधिकार पत्र के अनुसार:
- सड़क के गड्ढों की मरम्मत (Potholes): 3 दिन में निरीक्षण तथा 7 कार्य दिवस में पैच रिपेयर पूर्ण।
- खुले मैनहोल या टूटी नाली स्लैब (दुर्घटना खतरा): 2 घंटे में बैरिकेडिंग व 24 घंटे में नई स्लैब।
- नाली अवरोध एवं सड़कों पर जलभराव: 48 घंटे (2 कार्य दिवस) में नाली की सफाई एवं पानी निकासी।

# Section 3: Complaint Filing Process / शिकायत दर्ज करने की प्रक्रिया
Complaints must be registered through the Jaipur Samadhan portal with:
- Exact road segment and landmark
- Ward Number and Zone
- Brief description of cavity or blockage
सड़क का नाम, वार्ड नंबर, ज़ोन एवं गड्ढे या नाली का विवरण देकर समाधान पोर्टल पर दर्ज करें।

# Section 4: Contacts and Escalation / संपर्क एवं अधिकारी
- Control Room: 0141-2742823
- Escalation Officer: Junior Engineer (Civil) -> Executive Engineer (Engineering Wing)
नियंत्रण कक्ष: 0141-2742823 पर कॉल करें।
""",
    ),
]
