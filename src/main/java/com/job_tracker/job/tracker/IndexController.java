package com.job_tracker.job.tracker;


import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class IndexController {

    private final String googleClientId;

    public IndexController(@Value("${app.google.client-id:}") String googleClientId) {
        this.googleClientId = googleClientId == null ? "" : googleClientId.trim();
    }

        @GetMapping("/")
        public String showindexPage(){
            return "index";
        }

    @GetMapping("/Applications")
    public String showappPage(){
        return "Applications";
    }
    @GetMapping("/Companies")
    public String showComPage(){
        return "Companies";
    }
    @GetMapping("/Timeline")
    public  String showTimeLine(){
            return "Timeline";
    }

    @GetMapping("/Login")
    public String showLogin(Model model){
        model.addAttribute("googleClientId", googleClientId);
        return "Login";
    }

    @GetMapping("/Contacts")
    public  String showContact(){
        return "Contacts";
    }

    @GetMapping("/Resources")
    public  String showResources(){
        return "Resources";
    }
    @GetMapping("/Home")
    public  String showHome(){
        return "Home";
    }

    @GetMapping("/About")
    public  String showAbout(){
        return "About";
    }

    @GetMapping("/Settings")
    public String showSettings(){
        return "Settings";
    }

}
