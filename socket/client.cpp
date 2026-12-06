#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
#include <cstdio>
#include <iostream>
#include <string>
using namespace std;
const int PORT = 9000;
int main(int argc, char* argv[]) {
    if (argc < 2) {
        cerr << "Use this method: ./client <server_ip> [message]\n";
        return 1;
    }
    string server_ip = argv[1];
    string message;
    if(argc>2){
        message=argv[2];
    }
    else{
        message="hello";
    }
    // 1. socket()
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0){ 
        perror("socket");
        return 1;
    }
    // Server ka address
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(PORT);
    if (inet_pton(AF_INET, server_ip.c_str(), &addr.sin_addr) != 1) {
        cerr << "Wrong IPv4 address: " << server_ip << "\n";
        return 1;
    }
    // 2. connect()  (Test 2 mein yahan "Connection refused" aayega)
    if (connect(fd, (sockaddr*)&addr, sizeof addr) < 0) {
        perror("connect");
        return 1;
    }
    cout << "Connected to " << server_ip << ":" << PORT << "\n";
    // 3. send() aur recv()
    send(fd, message.c_str(), message.size(), 0);
    char buffer[1024] = {};
    ssize_t n = recv(fd, buffer, sizeof buffer - 1, 0);
    if (n > 0) cout << "Server response: " << buffer << "\n";
    // 4. close()
    close(fd);
    return 0;
}