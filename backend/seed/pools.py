"""Static pools used by the deterministic seed. Everything here is fictional demo data."""

# (code, roll prefix, name)
DEPARTMENTS = [
    ("CSE", "CS", "Computer Science and Engineering"),
    ("IT", "IT", "Information Technology"),
    ("ECE", "EC", "Electronics and Communication Engineering"),
    ("MECH", "ME", "Mechanical Engineering"),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Arjun", "Rohan", "Karan", "Siddharth", "Ishaan", "Kabir", "Dhruv",
    "Ananya", "Diya", "Isha", "Kavya", "Meera", "Neha", "Pooja", "Riya", "Sanya", "Tanvi",
    "Yash", "Harsh", "Nikhil", "Rahul", "Varun", "Aman", "Tushar", "Omkar", "Pranav", "Sahil",
    "Priya", "Shruti", "Anjali", "Sneha", "Nidhi", "Ritika", "Mansi", "Payal", "Khushi", "Trisha",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patil", "Deshmukh", "Kulkarni", "Joshi", "Gupta", "Mehta", "Nair", "Iyer",
    "Reddy", "Rao", "Khan", "Shaikh", "Bansal", "Agarwal", "Thakur", "Pawar", "Jadhav", "Bhosale",
    "Chavan", "Wagh", "Mishra", "Pandey", "Tiwari", "Saxena", "Menon", "Pillai", "Kapoor", "Malhotra",
]

FIRST_YEAR_TITLES = {
    1: ["Engineering Mathematics I", "Engineering Physics", "Basic Electrical Engineering",
        "Fundamentals of Programming", "Communication Skills"],
    2: ["Engineering Mathematics II", "Engineering Chemistry", "Engineering Graphics",
        "Environmental Studies", "Workshop Practice"],
}

# Ten core areas per department. Semesters 3 to 8 use area (k % 10) at level (k // 10 + 1) for k = 0..29.
DEPT_AREAS = {
    "CSE": ["Data Structures", "Algorithms", "Operating Systems", "Database Systems", "Computer Networks",
            "Software Engineering", "Theory of Computation", "Compiler Design", "Machine Learning",
            "Cloud Computing"],
    "IT": ["Web Technologies", "Data Structures", "Database Systems", "Computer Networks",
           "Information Security", "Software Testing", "Mobile Computing", "Data Analytics",
           "Artificial Intelligence", "DevOps"],
    "ECE": ["Analog Circuits", "Digital Electronics", "Signals and Systems", "Communication Systems",
            "Microprocessors", "Control Systems", "VLSI Design", "Embedded Systems", "Antenna Theory",
            "Digital Signal Processing"],
    "MECH": ["Thermodynamics", "Fluid Mechanics", "Strength of Materials", "Machine Design",
             "Manufacturing Processes", "Heat Transfer", "Kinematics of Machinery",
             "Industrial Engineering", "CAD and CAM", "Automobile Engineering"],
}
LEVELS = ["I", "II", "III"]

# (name, capacity, type)
ROOMS = (
    [(f"A-10{i}", 60, "CLASSROOM") for i in range(1, 7)]
    + [("B-201", 40, "CLASSROOM"), ("B-202", 40, "CLASSROOM")]
    + [("B-203", 30, "CLASSROOM"), ("B-204", 30, "CLASSROOM")]
    + [("C-301", 24, "CLASSROOM"), ("C-302", 24, "CLASSROOM")]
    + [("S-1", 15, "SEMINAR"), ("S-2", 15, "SEMINAR")]
)

CLUBS = ["Coding Club", "Robotics Club", "Cultural Club", "Sports Club", "Photography Club",
         "Entrepreneurship Cell", "Literary Club", "Dramatics Club"]

SKILLS = ["Python", "C", "C++", "Java", "JavaScript", "SQL", "React", "Git", "Data Structures",
          "Communication", "Leadership", "MATLAB", "AutoCAD", "Embedded C", "Machine Learning", "Excel"]

CERTIFICATIONS = [
    ("Python for Everybody", "Online MOOC"), ("Cloud Fundamentals", "Cloud Training Academy"),
    ("SQL Fundamentals", "Coding Platform"), ("Problem Solving (Basic)", "Coding Platform"),
    ("Intro to Machine Learning", "Data Science Platform"), ("Embedded Systems Essentials", "NPTEL"),
    ("CAD Basics", "NPTEL"), ("Effective Communication", "NPTEL"),
]
PROJECT_TITLES = ["Campus Event Tracker", "Library Management System", "Weather Dashboard",
                  "Smart Attendance App", "Line Following Robot", "Portfolio Website",
                  "Expense Splitter", "Study Planner", "Home Automation Prototype", "Quiz Platform"]
HACKATHONS = ["College Hack Day", "Smart Campus Hackathon", "Open Innovation Sprint", "Code Relay 24"]
HACKATHON_RESULTS = ["Participant", "Finalist", "Winner", "Runner-up"]
COMPANIES = ["Orbit Software", "Bluepeak Systems", "Kestrel Analytics", "Meridian Technologies",
             "Vertex Engineering", "Lumen Infotech", "Crescent Manufacturing", "Altair Electronics"]
INTERN_ROLES = ["Software Intern", "Data Intern", "Embedded Intern", "Design Intern", "Operations Intern"]
GRIEVANCE_CATEGORIES = ["ACADEMIC", "FACILITIES", "ADMINISTRATIVE", "OTHER"]
