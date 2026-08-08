import { Component, inject } from '@angular/core';
import { RouterOutlet, RouterLink, RouterLinkActive } from '@angular/router';
import { NgIf, NgFor } from '@angular/common';
import { DemoService } from './core/services/demo.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, NgIf, NgFor],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App {
  // Inject demo service to display active persona reactively in TopBar
  protected demoService = inject(DemoService);
  
  // Navigation tabs config
  readonly navItems = [
    { label: 'Home', path: '/home', icon: 'home' },
    { label: 'Pay', path: '/payments/send', icon: 'send' },
    { label: 'Security', path: '/security', icon: 'security' },
    { label: 'History', path: '/history', icon: 'history' },
    { label: 'Profile', path: '/profile', icon: 'profile' }
  ];
}
